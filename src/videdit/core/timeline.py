"""Cálculo de tiempos de la línea de tiempo (video_track)."""

from dataclasses import dataclass

from videdit.models.presets import FitMode
from videdit.models.project import Project


@dataclass(frozen=True)
class ClipTiming:
    index: int
    clip_id: str
    media_id: str
    source_in: float
    source_out: float
    duration: float
    timeline_start: float
    timeline_end: float
    fit_mode: FitMode
    volume: float
    muted: bool


def compute_timeline(project: Project) -> tuple[list[ClipTiming], float]:
    """Calcula el intervalo [timeline_start, timeline_end] de cada clip y la duración total."""
    slots: list[ClipTiming] = []
    cursor = 0.0

    for idx, clip in enumerate(project.video_track):
        dur = round(clip.source_out - clip.source_in, 6)
        start = round(cursor, 6)
        end = round(cursor + dur, 6)
        slots.append(
            ClipTiming(
                index=idx,
                clip_id=clip.id,
                media_id=clip.media_id,
                source_in=clip.source_in,
                source_out=clip.source_out,
                duration=dur,
                timeline_start=start,
                timeline_end=end,
                fit_mode=clip.fit_mode,
                volume=clip.volume,
                muted=clip.muted,
            )
        )
        cursor = end

    return slots, round(cursor, 6)
