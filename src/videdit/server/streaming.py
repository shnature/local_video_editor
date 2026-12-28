"""Streaming HTTP de archivos multimedia locales con soporte estándar de cabeceras Range."""

import mimetypes
from pathlib import Path
import re
from typing import Iterator

from fastapi import HTTPException, Request
from fastapi.responses import StreamingResponse

_RANGE_RE = re.compile(r"^bytes=(\d*)-(\d*)$")
_CHUNK_SIZE = 256 * 1024
_MIME_FALLBACKS: dict[str, str] = {
    ".webp": "image/webp",
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".mp4": "video/mp4",
    ".mov": "video/quicktime",
    ".mkv": "video/x-matroska",
    ".webm": "video/webm",
    ".mp3": "audio/mpeg",
    ".wav": "audio/wav",
    ".m4a": "audio/mp4",
    ".aac": "audio/aac",
    ".ogg": "audio/ogg",
    ".flac": "audio/flac",
}


def _iter_file_range(path: Path, start: int, end: int) -> Iterator[bytes]:
    remaining = end - start + 1
    with path.open("rb") as handle:
        handle.seek(start)
        while remaining > 0:
            chunk = handle.read(min(_CHUNK_SIZE, remaining))
            if not chunk:
                break
            remaining -= len(chunk)
            yield chunk


def build_range_response(file_path: Path, request: Request) -> StreamingResponse:
    """Devuelve StreamingResponse (200 o 206) respetando la cabecera HTTP Range."""
    resolved = Path(file_path).resolve()
    if not resolved.is_file():
        raise HTTPException(status_code=404, detail=f"Archivo multimedia no encontrado: {resolved.name}")

    file_size = resolved.stat().st_size
    content_type, _ = mimetypes.guess_type(str(resolved))
    media_type = _MIME_FALLBACKS.get(resolved.suffix.lower()) or content_type or "application/octet-stream"

    base_headers = {
        "Accept-Ranges": "bytes",
        "Access-Control-Allow-Origin": "*",
        "Cross-Origin-Resource-Policy": "cross-origin",
        "Cache-Control": "no-cache",
    }

    range_header = request.headers.get("range")
    if not range_header:
        headers = {**base_headers, "Content-Length": str(file_size)}
        return StreamingResponse(
            _iter_file_range(resolved, 0, max(0, file_size - 1)),
            status_code=200,
            media_type=media_type,
            headers=headers,
        )

    match = _RANGE_RE.match(range_header.strip())
    if not match or file_size == 0:
        raise HTTPException(
            status_code=416,
            detail="Cabecera Range inválida o fuera de rango.",
            headers={"Content-Range": f"bytes */{file_size}"},
        )

    start_str, end_str = match.groups()
    if start_str == "" and end_str == "":
        raise HTTPException(
            status_code=416,
            detail="Cabecera Range vacía.",
            headers={"Content-Range": f"bytes */{file_size}"},
        )

    if start_str == "":
        suffix_len = int(end_str)
        start = max(0, file_size - suffix_len)
        end = file_size - 1
    else:
        start = int(start_str)
        end = int(end_str) if end_str != "" else file_size - 1

    if start >= file_size or end < start:
        raise HTTPException(
            status_code=416,
            detail="Rango solicitado fuera del tamaño del archivo.",
            headers={"Content-Range": f"bytes */{file_size}"},
        )

    end = min(end, file_size - 1)
    content_length = end - start + 1
    headers = {
        **base_headers,
        "Content-Range": f"bytes {start}-{end}/{file_size}",
        "Content-Length": str(content_length),
    }
    return StreamingResponse(
        _iter_file_range(resolved, start, end),
        status_code=206,
        media_type=media_type,
        headers=headers,
    )
