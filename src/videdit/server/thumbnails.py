"""Generación bajo demanda y caché en disco temporal de miniaturas JPEG con FFmpeg."""

import hashlib
from pathlib import Path
import subprocess
import tempfile

from videdit.exceptions import MediaError
from videdit.media.binaries import find_binary
from videdit.models.presets import MediaType


class ThumbnailCache:
    """Cachea miniaturas JPEG de 320px de ancho por archivo y mtime."""

    def __init__(self, cache_dir: Path | None = None) -> None:
        self.cache_dir = (
            Path(cache_dir).resolve()
            if cache_dir is not None
            else Path(tempfile.gettempdir()) / "videdit_thumbnails"
        )
        self.cache_dir.mkdir(parents=True, exist_ok=True)

    def get_or_create(self, file_path: Path, media_type: MediaType) -> Path:
        resolved = Path(file_path).resolve()
        if not resolved.is_file():
            raise MediaError(f"No se encontró el archivo multimedia: {resolved}")
        if media_type == MediaType.AUDIO:
            raise MediaError("Los archivos de solo audio no tienen miniatura visual.")

        stat = resolved.stat()
        key = hashlib.sha256(f"{resolved}|{stat.st_mtime_ns}|{stat.st_size}".encode("utf-8")).hexdigest()[:20]
        thumb_path = self.cache_dir / f"{key}.jpg"
        if thumb_path.is_file() and thumb_path.stat().st_size > 0:
            return thumb_path

        ffmpeg = str(find_binary("ffmpeg"))
        cmd = [ffmpeg, "-hide_banner", "-y"]
        if media_type == MediaType.VIDEO:
            cmd.extend(["-ss", "0.2"])
        cmd.extend(
            [
                "-i",
                str(resolved),
                "-frames:v",
                "1",
                "-vf",
                "scale=320:-2",
                "-q:v",
                "6",
                str(thumb_path),
            ]
        )
        res = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", shell=False)
        if res.returncode != 0 or not thumb_path.is_file():
            # Reintento en t=0.0 por si el video es muy corto (< 0.2s)
            if media_type == MediaType.VIDEO:
                cmd_retry = [
                    ffmpeg, "-hide_banner", "-y",
                    "-i", str(resolved),
                    "-frames:v", "1",
                    "-vf", "scale=320:-2",
                    "-q:v", "6",
                    str(thumb_path),
                ]
                res2 = subprocess.run(
                    cmd_retry, capture_output=True, text=True, encoding="utf-8", errors="replace", shell=False
                )
                if res2.returncode == 0 and thumb_path.is_file():
                    return thumb_path
            raise MediaError(f"No se pudo generar miniatura para '{resolved.name}'.")
        return thumb_path
