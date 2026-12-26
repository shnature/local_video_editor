"""Transcripción automática local para subtítulos mediante faster-whisper."""

from collections.abc import Callable
from dataclasses import dataclass
import os
from pathlib import Path
import subprocess
import tempfile

from videdit.core.storage import resolve_media_path
from videdit.exceptions import MediaError, RenderError
from videdit.media.binaries import find_binary
from videdit.media.compiler import build_render_command
from videdit.models.presets import ProjectPreset
from videdit.models.project import Project, SubtitleItem


@dataclass(frozen=True)
class TranscriptSegment:
    start: float
    end: float
    text: str


TranscriberFn = Callable[[Path, str, str | None], tuple[list[TranscriptSegment], str | None]]


def default_max_chars_for_project(project: Project) -> int:
    """Devuelve el límite recomendado de caracteres por línea según 9:16 (22) o 16:9 (42)."""
    if (
        project.settings.preset == ProjectPreset.INSTAGRAM_REELS
        or project.settings.height > project.settings.width
    ):
        return 22
    return 42


def _wrap_words(text: str, max_chars: int) -> list[str]:
    words = text.split()
    if not words:
        return []
    lines: list[str] = []
    current = words[0]
    for word in words[1:]:
        if len(current) + 1 + len(word) <= max_chars:
            current = f"{current} {word}"
        else:
            lines.append(current)
            current = word
    lines.append(current)
    return lines


def wrap_and_split_segments(
    segments: list[TranscriptSegment],
    max_chars_per_line: int,
    max_lines: int = 2,
) -> list[TranscriptSegment]:
    """Envuelve texto y divide segmentos largos en bloques de máximo `max_lines` líneas."""
    result: list[TranscriptSegment] = []
    for seg in segments:
        cleaned = " ".join(seg.text.split())
        if not cleaned or seg.end <= seg.start:
            continue

        lines = _wrap_words(cleaned, max_chars=max(8, max_chars_per_line))
        if len(lines) <= max_lines:
            result.append(
                TranscriptSegment(
                    start=round(seg.start, 3),
                    end=round(seg.end, 3),
                    text="\n".join(lines),
                )
            )
            continue

        # Agrupa las líneas en bloques de tamaño max_lines y reparte el tiempo proporcionalmente
        chunks = [
            "\n".join(lines[i : i + max_lines])
            for i in range(0, len(lines), max_lines)
        ]
        weights = [max(1, len(c.replace("\n", ""))) for c in chunks]
        total_weight = sum(weights)
        total_dur = seg.end - seg.start
        cursor = seg.start

        for idx, (chunk_text, weight) in enumerate(zip(chunks, weights)):
            if idx == len(chunks) - 1:
                chunk_end = seg.end
            else:
                chunk_end = cursor + total_dur * (weight / total_weight)
            if chunk_end > cursor + 0.01:
                result.append(
                    TranscriptSegment(
                        start=round(cursor, 3),
                        end=round(chunk_end, 3),
                        text=chunk_text,
                    )
                )
            cursor = chunk_end

    return result


def extract_audio_wav(
    project: Project,
    project_path: Path,
    wav_path: Path,
    media_id: str | None = None,
    ffmpeg_bin: Path | None = None,
) -> Path:
    """Extrae audio WAV 16 kHz mono desde un media_id o desde el timeline compuesto del proyecto."""
    binary = ffmpeg_bin or find_binary("ffmpeg")
    resolved_wav = Path(wav_path).resolve()
    resolved_wav.parent.mkdir(parents=True, exist_ok=True)

    if media_id is not None:
        asset = project.media.get(media_id)
        if asset is None:
            raise MediaError(f"No existe ningún recurso multimedia con id '{media_id}'.")
        if not asset.has_audio:
            raise MediaError(f"El recurso '{media_id}' no contiene pista de audio para transcribir.")
        media_file = resolve_media_path(asset.path, project_path)
        if not media_file.is_file():
            raise MediaError(f"Falta el archivo multimedia '{media_file}'.")
        cmd = [
            str(binary),
            "-hide_banner",
            "-y",
            "-i",
            str(media_file),
            "-vn",
            "-ac",
            "1",
            "-ar",
            "16000",
            "-c:a",
            "pcm_s16le",
            str(resolved_wav),
        ]
    else:
        # Reutilizamos el grafo de audio del compilador (respetando cortes y transiciones xfade)
        full_cmd = build_render_command(
            project=project,
            project_path=project_path,
            output_path=resolved_wav,
            ffmpeg_bin=binary,
        )
        fc_idx = full_cmd.index("-filter_complex")
        map_v_idx = full_cmd.index("-map", fc_idx)
        video_label = full_cmd[map_v_idx + 1]
        second_map_idx = full_cmd.index("-map", map_v_idx + 2)
        audio_label = full_cmd[second_map_idx + 1]
        fc_with_sink = f"{full_cmd[fc_idx + 1]};{video_label}nullsink"
        cmd = [
            *full_cmd[: fc_idx + 1],
            fc_with_sink,
            "-map",
            audio_label,
            "-vn",
            "-ac",
            "1",
            "-ar",
            "16000",
            "-c:a",
            "pcm_s16le",
            str(resolved_wav),
        ]

    res = subprocess.run(
        cmd,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        shell=False,
    )
    if res.returncode != 0 or not resolved_wav.is_file():
        tail = "\n".join((res.stderr or "").splitlines()[-8:])
        raise RenderError(f"No se pudo extraer el audio para transcripción:\n{tail}")
    return resolved_wav


def _load_wav_float32(wav_path: Path):
    """Lee un WAV PCM16 mono 16 kHz como array float32 [-1, 1] sin depender de PyAV."""
    import wave

    import numpy as np

    with wave.open(str(wav_path), "rb") as wf:
        raw_frames = wf.readframes(wf.getnframes())
    samples = np.frombuffer(raw_frames, dtype=np.int16).astype(np.float32) / 32768.0
    return samples


def transcribe_audio_file(
    wav_path: Path,
    model_size: str = "small",
    language: str | None = None,
    device: str = "cpu",
    compute_type: str = "int8",
) -> tuple[list[TranscriptSegment], str | None]:
    """Transcribe un archivo WAV localmente usando faster-whisper."""
    try:
        from faster_whisper import WhisperModel  # type: ignore[import-not-found]
    except ImportError as exc:
        raise MediaError(
            "La transcripción local requiere 'faster-whisper'. "
            "Instálalo con: uv pip install faster-whisper (o uv sync --extra asr)."
        ) from exc

    try:
        audio_array = _load_wav_float32(wav_path)
        model = WhisperModel(model_size, device=device, compute_type=compute_type)
        raw_segments, info = model.transcribe(audio_array, language=language, vad_filter=True)
        segments: list[TranscriptSegment] = []
        for seg in raw_segments:
            text = (seg.text or "").strip()
            if text and seg.end > seg.start:
                segments.append(
                    TranscriptSegment(
                        start=round(float(seg.start), 3),
                        end=round(float(seg.end), 3),
                        text=text,
                    )
                )
        detected_lang = getattr(info, "language", language)
        return segments, detected_lang
    except Exception as exc:
        raise MediaError(f"Error al transcribir con faster-whisper: {exc}") from exc


def generate_auto_subtitles(
    project: Project,
    project_path: Path,
    media_id: str | None = None,
    model_size: str = "small",
    language: str | None = None,
    max_chars_per_line: int | None = None,
    append: bool = False,
    transcriber: TranscriberFn | None = None,
    ffmpeg_bin: Path | None = None,
) -> tuple[list[SubtitleItem], str | None]:
    """Genera subtítulos locales y los carga en project.subtitles.items (limpiando WAV temporal)."""
    fd, tmp_name = tempfile.mkstemp(prefix="videdit_asr_", suffix=".wav")
    os.close(fd)
    wav_path = Path(tmp_name)

    try:
        extract_audio_wav(
            project=project,
            project_path=project_path,
            wav_path=wav_path,
            media_id=media_id,
            ffmpeg_bin=ffmpeg_bin,
        )
        run_asr = transcriber or (
            lambda p, m, lang: transcribe_audio_file(p, model_size=m, language=lang)
        )
        raw_segments, detected_lang = run_asr(wav_path, model_size, language)
    finally:
        if wav_path.exists():
            wav_path.unlink(missing_ok=True)

    limit = max_chars_per_line or default_max_chars_for_project(project)
    formatted = wrap_and_split_segments(raw_segments, max_chars_per_line=limit, max_lines=2)

    existing_ids = {item.id for item in project.subtitles.items} if append else set()
    new_items: list[SubtitleItem] = []
    counter = 1
    for seg in formatted:
        while f"s{counter}" in existing_ids:
            counter += 1
        sub_id = f"s{counter}"
        existing_ids.add(sub_id)
        new_items.append(SubtitleItem(id=sub_id, start=seg.start, end=seg.end, text=seg.text))

    if append:
        project.subtitles.items.extend(new_items)
        project.subtitles.items.sort(key=lambda s: (s.start, s.end, s.id))
    else:
        project.subtitles.items = new_items

    return new_items, detected_lang
