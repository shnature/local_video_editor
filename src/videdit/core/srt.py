"""Parser y serializador estándar para archivos de subtítulos .srt."""

import re

from videdit.exceptions import TimelineError
from videdit.models.project import SubtitleItem

_TIMECODE_RE = re.compile(
    r"^\s*(\d{1,2}):(\d{2}):(\d{2})[,.](\d{3})\s*-->\s*(\d{1,2}):(\d{2}):(\d{2})[,.](\d{3})(?:\s+.*)?$"
)


def _to_seconds(h: str, m: str, s: str, ms: str) -> float:
    minutes = int(m)
    seconds = int(s)
    if minutes >= 60 or seconds >= 60:
        raise ValueError("Minutos o segundos fuera de rango (00–59).")
    return round(int(h) * 3600 + minutes * 60 + seconds + int(ms) / 1000.0, 6)


def _format_timestamp(seconds: float) -> str:
    total_ms = max(0, int(round(seconds * 1000)))
    hours, rem = divmod(total_ms, 3_600_000)
    minutes, rem = divmod(rem, 60_000)
    secs, ms = divmod(rem, 1000)
    return f"{hours:02d}:{minutes:02d}:{secs:02d},{ms:03d}"


def parse_srt(content: str, id_prefix: str = "s", start_index: int = 1) -> list[SubtitleItem]:
    """Parsea contenido .srt (UTF-8 con/sin BOM, CRLF/LF) a una lista validada de SubtitleItem."""
    cleaned = content.lstrip("\ufeff").replace("\r\n", "\n").replace("\r", "\n")
    raw_blocks = re.split(r"\n\s*\n", cleaned.strip())
    if not cleaned.strip():
        return []

    items: list[SubtitleItem] = []
    counter = start_index

    for block_num, block in enumerate(raw_blocks, start=1):
        lines = [line for line in block.split("\n") if line.strip() != ""]
        if not lines:
            continue

        tc_line_idx = 0
        if len(lines) >= 2 and lines[0].strip().isdigit() and "-->" in lines[1]:
            tc_line_idx = 1

        match = _TIMECODE_RE.match(lines[tc_line_idx])
        if not match:
            raise TimelineError(
                f"Bloque SRT #{block_num} inválido: no se encontró un rango de tiempo válido ('{lines[tc_line_idx]}')."
            )

        try:
            start = _to_seconds(*match.groups()[:4])
            end = _to_seconds(*match.groups()[4:])
        except ValueError as exc:
            raise TimelineError(f"Bloque SRT #{block_num} inválido: {exc}") from exc

        if end <= start:
            raise TimelineError(
                f"Bloque SRT #{block_num} inválido: el tiempo final ({end:.3f}s) debe ser mayor que el inicial ({start:.3f}s)."
            )

        text_lines = lines[tc_line_idx + 1 :]
        text = "\n".join(text_lines).strip()
        if not text:
            raise TimelineError(f"Bloque SRT #{block_num} inválido: no contiene texto.")

        items.append(
            SubtitleItem(
                id=f"{id_prefix}{counter}",
                start=start,
                end=end,
                text=text,
            )
        )
        counter += 1

    return items


def format_srt(items: list[SubtitleItem]) -> str:
    """Serializa una lista de SubtitleItem a formato .srt estándar ordenado cronológicamente."""
    ordered = sorted(items, key=lambda item: (item.start, item.end, item.id))
    blocks: list[str] = []
    for idx, item in enumerate(ordered, start=1):
        blocks.append(
            f"{idx}\n{_format_timestamp(item.start)} --> {_format_timestamp(item.end)}\n{item.text.strip()}"
        )
    return ("\n\n".join(blocks) + "\n") if blocks else ""
