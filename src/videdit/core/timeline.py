"""Cálculo de tiempos de la línea de tiempo (video_track) con soporte de solapamientos xfade."""

from dataclasses import dataclass

from videdit.models.presets import FitMode, TransitionType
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
    fade_in: float = 0.0
    fade_out: float = 0.0
    transition_out_type: TransitionType | None = None
    transition_out_duration: float = 0.0


def compute_timeline(project: Project) -> tuple[list[ClipTiming], float]:
    """Calcula el intervalo [timeline_start, timeline_end] descontando solapamientos de transition_out."""
    slots: list[ClipTiming] = []
    cursor = 0.0
    total_clips = len(project.video_track)

    for idx, clip in enumerate(project.video_track):
        dur = round(clip.source_out - clip.source_in, 6)
        start = round(cursor, 6)
        end = round(cursor + dur, 6)

        has_next = idx < total_clips - 1
        trans = clip.transition_out if has_next else None
        trans_type = trans.type if trans is not None else None
        trans_dur = round(trans.duration, 6) if trans is not None else 0.0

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
                fade_in=clip.fade_in,
                fade_out=clip.fade_out,
                transition_out_type=trans_type,
                transition_out_duration=trans_dur,
            )
        )
        # El siguiente clip comienza 'trans_dur' antes del final del actual debido a xfade/acrossfade.
        cursor = round(end - trans_dur, 6)

    total_duration = slots[-1].timeline_end if slots else 0.0
    return slots, round(total_duration, 6)
