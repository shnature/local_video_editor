"""Inspección de archivos multimedia mediante ffprobe."""

import json
import subprocess
from pathlib import Path
from typing import Any

from videdit.exceptions import MediaError
from videdit.media.binaries import find_binary
from videdit.models.presets import (
    SUPPORTED_EXTENSIONS,
    MediaType,
    detect_media_type_from_extension,
)
from videdit.models.project import MediaAsset


def _parse_fps(value: str | None) -> float | None:
    if not value or value in ("0/0", "N/A"):
        return None
    if "/" in value:
        num_str, den_str = value.split("/", 1)
        try:
            num = float(num_str)
            den = float(den_str)
            if den <= 0 or num <= 0:
                return None
            return round(num / den, 4)
        except ValueError:
            return None
    try:
        parsed = float(value)
        return round(parsed, 4) if parsed > 0 else None
    except ValueError:
        return None


def _parse_rotation(video_stream: dict[str, Any]) -> int:
    tags = video_stream.get("tags") or {}
    raw_rotate = tags.get("rotate")
    if raw_rotate is not None:
        try:
            return int(round(float(raw_rotate))) % 360
        except (TypeError, ValueError):
            pass

    for side_data in video_stream.get("side_data_list") or []:
        if "rotation" in side_data:
            try:
                return int(round(float(side_data["rotation"]))) % 360
            except (TypeError, ValueError):
                pass
    return 0


def _parse_duration(stream: dict[str, Any] | None, fmt: dict[str, Any]) -> float | None:
    for source in (fmt, stream or {}):
        raw = source.get("duration")
        if raw is not None and raw != "N/A":
            try:
                value = float(raw)
                if value >= 0:
                    return round(value, 6)
            except (TypeError, ValueError):
                continue
    return None


def probe_media(file_path: Path, ffprobe_bin: Path | None = None) -> MediaAsset:
    """Inspecciona un archivo local con ffprobe y devuelve un MediaAsset con sus metadatos."""
    path = Path(file_path)
    if not path.exists():
        raise MediaError(f"No se encontró el archivo multimedia: {path}")
    if not path.is_file():
        raise MediaError(f"La ruta multimedia no es un archivo válido: {path}")

    media_type = detect_media_type_from_extension(path)
    if media_type is None:
        supported = ", ".join(sorted(SUPPORTED_EXTENSIONS.keys()))
        raise MediaError(
            f"Formato no soportado para '{path.name}'. Extensiones permitidas: {supported}"
        )

    binary = ffprobe_bin or find_binary("ffprobe")
    cmd = [
        str(binary),
        "-v",
        "error",
        "-print_format",
        "json",
        "-show_format",
        "-show_streams",
        str(path.resolve()),
    ]
    result = subprocess.run(
        cmd,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        shell=False,
    )
    if result.returncode != 0:
        detail = (result.stderr or "").strip() or "ffprobe devolvió un error sin detalle."
        raise MediaError(f"No se pudo inspeccionar '{path.name}' con ffprobe: {detail}")

    try:
        data = json.loads(result.stdout)
    except json.JSONDecodeError as exc:
        raise MediaError(f"Respuesta JSON inválida de ffprobe para '{path.name}'.") from exc

    streams: list[dict[str, Any]] = data.get("streams") or []
    fmt: dict[str, Any] = data.get("format") or {}

    video_stream = next((s for s in streams if s.get("codec_type") == "video"), None)
    audio_stream = next((s for s in streams if s.get("codec_type") == "audio"), None)

    if media_type in (MediaType.VIDEO, MediaType.IMAGE) and video_stream is None:
        raise MediaError(f"El archivo '{path.name}' no contiene una pista de video o imagen válida.")
    if media_type == MediaType.AUDIO and audio_stream is None:
        raise MediaError(f"El archivo '{path.name}' no contiene una pista de audio válida.")

    width: int | None = None
    height: int | None = None
    fps: float | None = None
    rotation = 0

    if video_stream is not None:
        raw_w = video_stream.get("width")
        raw_h = video_stream.get("height")
        width = int(raw_w) if raw_w else None
        height = int(raw_h) if raw_h else None
        rotation = _parse_rotation(video_stream)
        # FFmpeg aplica autorotación por defecto; reflejamos las dimensiones visibles finales.
        if width and height and rotation in (90, 270):
            width, height = height, width
        if media_type == MediaType.VIDEO:
            fps = _parse_fps(video_stream.get("avg_frame_rate")) or _parse_fps(
                video_stream.get("r_frame_rate")
            )

    duration: float | None = None
    if media_type != MediaType.IMAGE:
        duration = _parse_duration(video_stream or audio_stream, fmt)
        if duration is None or duration <= 0:
            raise MediaError(f"No se pudo determinar la duración válida de '{path.name}'.")

    return MediaAsset(
        path=str(path.resolve()),
        type=media_type,
        duration=duration,
        width=width,
        height=height,
        fps=fps,
        has_audio=audio_stream is not None,
        rotation=rotation,
    )
