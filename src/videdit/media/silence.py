"""Detección de silencios mediante el filtro nativo silencedetect de FFmpeg."""

from dataclasses import dataclass
from pathlib import Path
import re
import subprocess

from videdit.exceptions import MediaError
from videdit.media.binaries import find_binary
from videdit.media.probe import probe_media

_SILENCE_START_RE = re.compile(r"silence_start:\s*([0-9]+(?:\.[0-9]+)?)")
_SILENCE_END_RE = re.compile(r"silence_end:\s*([0-9]+(?:\.[0-9]+)?)")


@dataclass(frozen=True)
class TimeInterval:
    start: float
    end: float

    @property
    def duration(self) -> float:
        return round(max(0.0, self.end - self.start), 6)

    def to_dict(self) -> dict[str, float]:
        return {"start": self.start, "end": self.end, "duration": self.duration}


@dataclass(frozen=True)
class SilenceReport:
    duration: float
    silences: list[TimeInterval]
    speech_segments: list[TimeInterval]

    def to_dict(self) -> dict[str, object]:
        return {
            "duration": self.duration,
            "silence_count": len(self.silences),
            "speech_count": len(self.speech_segments),
            "silences": [s.to_dict() for s in self.silences],
            "speech_segments": [s.to_dict() for s in self.speech_segments],
        }


def parse_silencedetect_stderr(stderr: str, total_duration: float) -> list[TimeInterval]:
    """Extrae intervalos silenciosos desde la salida stderr de FFmpeg silencedetect."""
    silences: list[TimeInterval] = []
    pending_start: float | None = None

    for line in stderr.splitlines():
        m_start = _SILENCE_START_RE.search(line)
        if m_start:
            pending_start = round(float(m_start.group(1)), 6)
            continue

        m_end = _SILENCE_END_RE.search(line)
        if m_end:
            end_val = round(min(float(m_end.group(1)), total_duration), 6)
            start_val = pending_start if pending_start is not None else 0.0
            if end_val > start_val:
                silences.append(TimeInterval(start=start_val, end=end_val))
            pending_start = None

    if pending_start is not None and total_duration > pending_start:
        silences.append(TimeInterval(start=pending_start, end=round(total_duration, 6)))

    return silences


def invert_silences_to_speech(
    silences: list[TimeInterval],
    range_start: float,
    range_end: float,
) -> list[TimeInterval]:
    """Devuelve los segmentos complementarios (con sonido) dentro de [range_start, range_end]."""
    clipped: list[TimeInterval] = []
    for s in sorted(silences, key=lambda item: item.start):
        s_start = max(range_start, s.start)
        s_end = min(range_end, s.end)
        if s_end > s_start + 1e-4:
            clipped.append(TimeInterval(start=round(s_start, 6), end=round(s_end, 6)))

    speech: list[TimeInterval] = []
    cursor = round(range_start, 6)
    for s in clipped:
        if s.start > cursor + 1e-4:
            speech.append(TimeInterval(start=cursor, end=s.start))
        cursor = max(cursor, s.end)
    if range_end > cursor + 1e-4:
        speech.append(TimeInterval(start=cursor, end=round(range_end, 6)))
    return speech


def compute_padded_speech_segments(
    speech_segments: list[TimeInterval],
    clip_start: float,
    clip_end: float,
    padding: float = 0.12,
) -> list[TimeInterval]:
    """Aplica padding natural alrededor de cada segmento hablado y fusiona solapamientos."""
    if padding < 0:
        raise MediaError("El padding no puede ser negativo.")
    if not speech_segments:
        return []

    expanded: list[TimeInterval] = []
    for seg in sorted(speech_segments, key=lambda item: item.start):
        s_start = round(max(clip_start, seg.start - padding), 6)
        s_end = round(min(clip_end, seg.end + padding), 6)
        if s_end <= s_start + 1e-4:
            continue
        if expanded and s_start <= expanded[-1].end + 1e-4:
            expanded[-1] = TimeInterval(start=expanded[-1].start, end=max(expanded[-1].end, s_end))
        else:
            expanded.append(TimeInterval(start=s_start, end=s_end))
    return expanded


def detect_silences(
    file_path: Path,
    noise_db: float = -35.0,
    min_duration: float = 0.6,
    source_in: float | None = None,
    source_out: float | None = None,
    ffmpeg_bin: Path | None = None,
) -> SilenceReport:
    """Detecta silencios en un archivo multimedia local usando FFmpeg silencedetect."""
    if min_duration <= 0:
        raise MediaError("min_duration debe ser mayor que 0.")

    resolved = Path(file_path).resolve()
    asset = probe_media(resolved)
    if not asset.has_audio:
        raise MediaError(f"El archivo '{resolved.name}' no contiene pista de audio para detectar silencios.")
    if asset.duration is None or asset.duration <= 0:
        raise MediaError(f"No se pudo determinar la duración de '{resolved.name}'.")

    range_start = 0.0 if source_in is None else max(0.0, source_in)
    range_end = asset.duration if source_out is None else min(asset.duration, source_out)
    if range_end <= range_start:
        raise MediaError("El rango especificado para detectar silencios es inválido.")

    binary = str(ffmpeg_bin or find_binary("ffmpeg"))
    cmd = [
        binary,
        "-hide_banner",
        "-i",
        str(resolved),
        "-af",
        f"silencedetect=noise={noise_db:.1f}dB:d={min_duration:.3f}",
        "-f",
        "null",
        "-",
    ]
    res = subprocess.run(
        cmd,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        shell=False,
    )
    if res.returncode != 0:
        raise MediaError(f"Error al analizar silencios en '{resolved.name}' con FFmpeg.")

    raw_silences = parse_silencedetect_stderr(res.stderr or "", asset.duration)
    clipped_silences = [
        TimeInterval(start=round(max(range_start, s.start), 6), end=round(min(range_end, s.end), 6))
        for s in raw_silences
        if min(range_end, s.end) > max(range_start, s.start) + 1e-4
    ]
    speech = invert_silences_to_speech(clipped_silences, range_start, range_end)
    return SilenceReport(
        duration=round(range_end - range_start, 6),
        silences=clipped_silences,
        speech_segments=speech,
    )
