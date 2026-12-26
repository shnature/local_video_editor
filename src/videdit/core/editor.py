"""Operaciones atómicas y validadas sobre proyectos, media y clips."""

from pathlib import Path
from typing import Any

from videdit.core.storage import format_media_path, resolve_media_path, save_project
from videdit.core.timeline import compute_timeline
from videdit.exceptions import ProjectError, TimelineError
from videdit.media.probe import probe_media
from videdit.models.presets import (
    DEFAULT_IMAGE_DURATION,
    FitMode,
    MediaType,
    ProjectPreset,
)
from videdit.models.project import MediaAsset, Project, ProjectSettings, VideoClip


def _next_id(prefix: str, existing_ids: set[str]) -> str:
    counter = 1
    while f"{prefix}{counter}" in existing_ids:
        counter += 1
    return f"{prefix}{counter}"


def _find_clip_index(project: Project, clip_id: str) -> int:
    for idx, clip in enumerate(project.video_track):
        if clip.id == clip_id:
            return idx
    raise TimelineError(f"No existe ningún clip con id '{clip_id}' en video_track.")


def create_project(
    project_path: Path,
    preset: ProjectPreset = ProjectPreset.YOUTUBE_1080P,
    name: str | None = None,
    fps: int = 30,
) -> Project:
    """Crea un nuevo proyecto con el preset indicado y lo guarda en disco."""
    path = Path(project_path)
    project_name = (name or path.stem or "proyecto").strip()
    if not project_name:
        raise ProjectError("El nombre del proyecto no puede estar vacío.")

    try:
        settings = ProjectSettings.from_preset(preset=preset, fps=fps)
    except ValueError as exc:
        raise ProjectError(str(exc)) from exc

    project = Project(name=project_name, settings=settings)
    save_project(project, path)
    return project


def set_project_preset(
    project: Project,
    preset: ProjectPreset,
    fps: int | None = None,
) -> Project:
    """Actualiza el preset y resolución del proyecto preservando media y clips."""
    target_fps = fps if fps is not None else project.settings.fps
    try:
        new_settings = ProjectSettings.from_preset(preset=preset, fps=target_fps)
    except ValueError as exc:
        raise ProjectError(str(exc)) from exc
    new_settings.background_color = project.settings.background_color
    project.settings = new_settings
    return project


def import_media(
    project: Project,
    project_path: Path,
    media_path: Path,
    ffprobe_bin: Path | None = None,
) -> tuple[str, MediaAsset, bool]:
    """Importa un archivo multimedia de forma no destructiva. Devuelve (media_id, asset, created)."""
    resolved_target = Path(media_path).resolve()

    for existing_id, existing_asset in project.media.items():
        if resolve_media_path(existing_asset.path, project_path) == resolved_target:
            return existing_id, existing_asset, False

    asset = probe_media(resolved_target, ffprobe_bin=ffprobe_bin)
    asset.path = format_media_path(resolved_target, project_path)

    media_id = _next_id("m", set(project.media.keys()))
    project.media[media_id] = asset
    return media_id, asset, True


def add_clip(
    project: Project,
    media_id: str,
    source_in: float = 0.0,
    source_out: float | None = None,
    duration: float | None = None,
    fit_mode: FitMode = FitMode.COVER,
    volume: float = 1.0,
    muted: bool = False,
    index: int | None = None,
) -> VideoClip:
    """Añade un clip de video o imagen a video_track validando rangos."""
    asset = project.media.get(media_id)
    if asset is None:
        raise TimelineError(f"No existe ningún recurso multimedia con id '{media_id}'.")
    if asset.type == MediaType.AUDIO:
        raise TimelineError(
            f"El recurso '{media_id}' es de tipo audio y no puede añadirse a video_track."
        )

    if asset.type == MediaType.IMAGE:
        clip_in = 0.0
        clip_out = duration if duration is not None else (
            source_out if source_out is not None else DEFAULT_IMAGE_DURATION
        )
        if clip_out <= 0:
            raise TimelineError("La duración de un clip de imagen debe ser mayor que 0.")
    else:
        if asset.duration is None or asset.duration <= 0:
            raise TimelineError(f"El video '{media_id}' no tiene una duración válida.")
        clip_in = source_in
        if source_out is not None:
            clip_out = source_out
        elif duration is not None:
            clip_out = clip_in + duration
        else:
            clip_out = asset.duration

        if clip_in < 0:
            raise TimelineError("source_in no puede ser negativo.")
        if clip_out <= clip_in:
            raise TimelineError(
                f"Rango inválido: source_out ({clip_out}) debe ser mayor que source_in ({clip_in})."
            )
        if clip_out > asset.duration + 1e-3:
            raise TimelineError(
                f"source_out ({clip_out:.3f}s) excede la duración del video ({asset.duration:.3f}s)."
            )
        clip_out = min(clip_out, asset.duration)

    if not (0.0 <= volume <= 2.0):
        raise TimelineError("El volumen debe estar entre 0.0 y 2.0.")

    existing_ids = {clip.id for clip in project.video_track}
    clip = VideoClip(
        id=_next_id("c", existing_ids),
        media_id=media_id,
        source_in=round(clip_in, 6),
        source_out=round(clip_out, 6),
        fit_mode=fit_mode,
        volume=volume,
        muted=muted,
    )

    if index is None:
        project.video_track.append(clip)
    else:
        if index < 0 or index > len(project.video_track):
            raise TimelineError(
                f"Índice fuera de rango ({index}). Debe estar entre 0 y {len(project.video_track)}."
            )
        project.video_track.insert(index, clip)

    return clip


def trim_clip(
    project: Project,
    clip_id: str,
    source_in: float | None = None,
    source_out: float | None = None,
) -> VideoClip:
    """Recorta source_in y/o source_out de un clip existente."""
    idx = _find_clip_index(project, clip_id)
    clip = project.video_track[idx]
    asset = project.media.get(clip.media_id)
    if asset is None:
        raise TimelineError(f"El recurso '{clip.media_id}' referenciado por '{clip_id}' no existe.")

    new_in = clip.source_in if source_in is None else source_in
    new_out = clip.source_out if source_out is None else source_out

    if new_in < 0:
        raise TimelineError("source_in no puede ser negativo.")
    if new_out <= new_in:
        raise TimelineError(
            f"Rango inválido: source_out ({new_out}) debe ser mayor que source_in ({new_in})."
        )
    if asset.type == MediaType.VIDEO and asset.duration is not None:
        if new_out > asset.duration + 1e-3:
            raise TimelineError(
                f"source_out ({new_out:.3f}s) excede la duración del video ({asset.duration:.3f}s)."
            )
        new_out = min(new_out, asset.duration)

    clip.source_in = round(new_in, 6)
    clip.source_out = round(new_out, 6)
    return clip


def split_clip(
    project: Project,
    clip_id: str,
    at_seconds: float,
) -> tuple[VideoClip, VideoClip]:
    """Divide un clip en dos clips contiguos en el punto relativo at_seconds."""
    idx = _find_clip_index(project, clip_id)
    clip = project.video_track[idx]
    dur = clip.duration

    if at_seconds <= 0 or at_seconds >= dur:
        raise TimelineError(
            f"El punto de división ({at_seconds}s) debe estar estrictamente entre 0 y {dur:.3f}s."
        )

    split_point = round(clip.source_in + at_seconds, 6)
    existing_ids = {c.id for c in project.video_track}

    first = VideoClip(
        id=clip.id,
        media_id=clip.media_id,
        source_in=clip.source_in,
        source_out=split_point,
        fit_mode=clip.fit_mode,
        volume=clip.volume,
        muted=clip.muted,
    )
    second = VideoClip(
        id=_next_id("c", existing_ids),
        media_id=clip.media_id,
        source_in=split_point,
        source_out=clip.source_out,
        fit_mode=clip.fit_mode,
        volume=clip.volume,
        muted=clip.muted,
        transition_out=clip.transition_out,
    )

    project.video_track[idx : idx + 1] = [first, second]
    return first, second


def move_clip(project: Project, clip_id: str, to_index: int) -> list[VideoClip]:
    """Mueve un clip a una nueva posición (0..N-1) dentro de video_track."""
    if to_index < 0 or to_index >= len(project.video_track):
        raise TimelineError(
            f"Índice destino fuera de rango ({to_index}). Debe estar entre 0 y {len(project.video_track) - 1}."
        )
    current_idx = _find_clip_index(project, clip_id)
    clip = project.video_track.pop(current_idx)
    project.video_track.insert(to_index, clip)
    return project.video_track


def remove_clip(project: Project, clip_id: str) -> VideoClip:
    """Elimina un clip de video_track sin borrar el asset de media ni el archivo original."""
    idx = _find_clip_index(project, clip_id)
    return project.video_track.pop(idx)


def update_clip(
    project: Project,
    clip_id: str,
    fit_mode: FitMode | None = None,
    volume: float | None = None,
    muted: bool | None = None,
) -> VideoClip:
    """Actualiza propiedades de encuadre o audio de un clip existente."""
    idx = _find_clip_index(project, clip_id)
    clip = project.video_track[idx]
    if fit_mode is not None:
        clip.fit_mode = fit_mode
    if volume is not None:
        if not (0.0 <= volume <= 2.0):
            raise TimelineError("El volumen debe estar entre 0.0 y 2.0.")
        clip.volume = volume
    if muted is not None:
        clip.muted = muted
    return clip


def get_project_summary(project: Project) -> dict[str, Any]:
    """Devuelve un resumen estructurado del proyecto, media y timeline calculado."""
    slots, total_duration = compute_timeline(project)
    return {
        "name": project.name,
        "version": project.version,
        "preset": project.settings.preset.value,
        "width": project.settings.width,
        "height": project.settings.height,
        "fps": project.settings.fps,
        "media_count": len(project.media),
        "clip_count": len(slots),
        "total_duration": total_duration,
        "clips": [
            {
                "index": s.index,
                "id": s.clip_id,
                "media_id": s.media_id,
                "source_in": s.source_in,
                "source_out": s.source_out,
                "duration": s.duration,
                "timeline_start": s.timeline_start,
                "timeline_end": s.timeline_end,
                "fit_mode": s.fit_mode.value,
                "volume": s.volume,
                "muted": s.muted,
            }
            for s in slots
        ],
    }
