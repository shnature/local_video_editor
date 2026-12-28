"""Operaciones atómicas y validadas sobre proyectos, media, clips, transiciones, audio, textos y subtítulos."""

from pathlib import Path
from typing import Any

from pydantic import ValidationError

from videdit.core.srt import format_srt, parse_srt
from videdit.core.storage import format_media_path, resolve_media_path, save_project
from videdit.core.timeline import compute_timeline
from videdit.exceptions import ProjectError, TimelineError
from videdit.media.probe import probe_media
from videdit.media.silence import compute_padded_speech_segments, detect_silences
from videdit.models.presets import (
    DEFAULT_FONT,
    DEFAULT_IMAGE_DURATION,
    DEFAULT_TRANSITION_DURATION,
    AudioTrackKind,
    FitMode,
    ImagePosition,
    MediaType,
    ProjectPreset,
    SubtitleStylePreset,
    TextPosition,
    TransitionType,
)
from videdit.models.project import (
    AudioClip,
    ImageOverlay,
    MediaAsset,
    Project,
    ProjectSettings,
    SubtitleItem,
    TextOverlay,
    TextStyle,
    Transition,
    VideoClip,
)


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


def _find_audio_index(project: Project, audio_id: str) -> int:
    for idx, item in enumerate(project.audio_track):
        if item.id == audio_id:
            return idx
    raise TimelineError(f"No existe ningún clip de audio con id '{audio_id}' en audio_track.")


def _find_text_index(project: Project, text_id: str) -> int:
    for idx, item in enumerate(project.text_track):
        if item.id == text_id:
            return idx
    raise TimelineError(f"No existe ningún texto con id '{text_id}' en text_track.")


def _find_subtitle_index(project: Project, subtitle_id: str) -> int:
    for idx, item in enumerate(project.subtitles.items):
        if item.id == subtitle_id:
            return idx
    raise TimelineError(f"No existe ningún subtítulo con id '{subtitle_id}'.")


def sanitize_transitions(project: Project) -> list[str]:
    """Limpia automáticamente transiciones inválidas tras editar clips y devuelve avisos en español."""
    warnings: list[str] = []
    clips = project.video_track
    n = len(clips)

    for idx, clip in enumerate(clips):
        trans = clip.transition_out
        if trans is None:
            continue

        if idx == n - 1:
            clip.transition_out = None
            warnings.append(
                f"Se eliminó la transición saliente de '{clip.id}' porque ahora es el último clip."
            )
            continue

        prev_trans_dur = (
            clips[idx - 1].transition_out.duration
            if idx > 0 and clips[idx - 1].transition_out is not None
            else 0.0
        )
        next_clip = clips[idx + 1]

        if trans.duration >= clip.duration - 1e-6 or trans.duration >= next_clip.duration - 1e-6:
            clip.transition_out = None
            warnings.append(
                f"Se eliminó la transición de '{clip.id}' ({trans.duration:.2f}s) porque iguala o supera "
                f"la duración de '{clip.id}' ({clip.duration:.2f}s) o '{next_clip.id}' ({next_clip.duration:.2f}s)."
            )
            continue

        if prev_trans_dur + trans.duration >= clip.duration - 1e-6:
            clip.transition_out = None
            warnings.append(
                f"Se eliminó la transición de '{clip.id}' ({trans.duration:.2f}s) porque combinada con "
                f"la transición entrante ({prev_trans_dur:.2f}s) excede la duración de '{clip.id}' ({clip.duration:.2f}s)."
            )

    return warnings


def _record_warnings(project: Project, warnings_out: list[str] | None) -> list[str]:
    warnings = sanitize_transitions(project)
    if warnings_out is not None:
        warnings_out.extend(warnings)
    return warnings


# --- Proyecto y media ---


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
    """Actualiza el preset y resolución del proyecto preservando media, clips y pistas."""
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


# --- Clips de video (video_track) ---


def add_clip(
    project: Project,
    media_id: str,
    source_in: float = 0.0,
    source_out: float | None = None,
    duration: float | None = None,
    fit_mode: FitMode = FitMode.COVER,
    volume: float = 1.0,
    muted: bool = False,
    fade_in: float = 0.0,
    fade_out: float = 0.0,
    index: int | None = None,
    warnings_out: list[str] | None = None,
) -> VideoClip:
    """Añade un clip de video o imagen a video_track validando rangos y fades."""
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
    try:
        clip = VideoClip(
            id=_next_id("c", existing_ids),
            media_id=media_id,
            source_in=round(clip_in, 6),
            source_out=round(clip_out, 6),
            fit_mode=fit_mode,
            volume=volume,
            muted=muted,
            fade_in=round(fade_in, 6),
            fade_out=round(fade_out, 6),
        )
    except ValidationError as exc:
        raise TimelineError(str(exc)) from exc

    if index is None:
        project.video_track.append(clip)
    else:
        if index < 0 or index > len(project.video_track):
            raise TimelineError(
                f"Índice fuera de rango ({index}). Debe estar entre 0 y {len(project.video_track)}."
            )
        project.video_track.insert(index, clip)

    _record_warnings(project, warnings_out)
    return clip


def trim_clip(
    project: Project,
    clip_id: str,
    source_in: float | None = None,
    source_out: float | None = None,
    warnings_out: list[str] | None = None,
) -> VideoClip:
    """Recorta source_in y/o source_out de un clip existente y sanea transiciones afectadas."""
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

    new_dur = round(new_out - new_in, 6)
    if clip.fade_in + clip.fade_out > new_dur + 1e-6:
        raise TimelineError(
            f"El recorte deja una duración ({new_dur:.3f}s) menor que los fades configurados "
            f"({clip.fade_in:.2f}s + {clip.fade_out:.2f}s)."
        )

    clip.source_in = round(new_in, 6)
    clip.source_out = round(new_out, 6)
    _record_warnings(project, warnings_out)
    return clip


def split_clip(
    project: Project,
    clip_id: str,
    at_seconds: float,
    warnings_out: list[str] | None = None,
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

    first_dur = round(split_point - clip.source_in, 6)
    second_dur = round(clip.source_out - split_point, 6)

    first = VideoClip(
        id=clip.id,
        media_id=clip.media_id,
        source_in=clip.source_in,
        source_out=split_point,
        fit_mode=clip.fit_mode,
        volume=clip.volume,
        muted=clip.muted,
        fade_in=min(clip.fade_in, first_dur),
        fade_out=0.0,
    )
    second = VideoClip(
        id=_next_id("c", existing_ids),
        media_id=clip.media_id,
        source_in=split_point,
        source_out=clip.source_out,
        fit_mode=clip.fit_mode,
        volume=clip.volume,
        muted=clip.muted,
        fade_in=0.0,
        fade_out=min(clip.fade_out, second_dur),
        transition_out=clip.transition_out,
    )

    project.video_track[idx : idx + 1] = [first, second]
    _record_warnings(project, warnings_out)
    return first, second


def move_clip(
    project: Project,
    clip_id: str,
    to_index: int,
    warnings_out: list[str] | None = None,
) -> list[VideoClip]:
    """Mueve un clip a una nueva posición (0..N-1) dentro de video_track."""
    if to_index < 0 or to_index >= len(project.video_track):
        raise TimelineError(
            f"Índice destino fuera de rango ({to_index}). Debe estar entre 0 y {len(project.video_track) - 1}."
        )
    current_idx = _find_clip_index(project, clip_id)
    clip = project.video_track.pop(current_idx)
    project.video_track.insert(to_index, clip)
    _record_warnings(project, warnings_out)
    return project.video_track


def remove_clip(
    project: Project,
    clip_id: str,
    warnings_out: list[str] | None = None,
) -> VideoClip:
    """Elimina un clip de video_track sin borrar el asset de media ni el archivo original."""
    idx = _find_clip_index(project, clip_id)
    removed = project.video_track.pop(idx)
    _record_warnings(project, warnings_out)
    return removed


def remove_clip_silences(
    project: Project,
    project_path: Path,
    clip_id: str,
    noise_db: float = -35.0,
    min_duration: float = 0.6,
    padding: float = 0.12,
    warnings_out: list[str] | None = None,
    ffmpeg_bin: Path | None = None,
) -> tuple[list[VideoClip], int]:
    """Detecta y recorta silencios largos en un clip, devolviendo (clips_resultantes, silencios_cortados)."""
    idx = _find_clip_index(project, clip_id)
    clip = project.video_track[idx]
    asset = project.media.get(clip.media_id)
    if asset is None:
        raise TimelineError(f"El recurso '{clip.media_id}' referenciado por '{clip_id}' no existe.")
    if asset.type != MediaType.VIDEO or not asset.has_audio:
        raise TimelineError(
            f"El clip '{clip_id}' no es un video con pista de audio; no se pueden recortar silencios."
        )

    media_file = resolve_media_path(asset.path, project_path)
    report = detect_silences(
        media_file,
        noise_db=noise_db,
        min_duration=min_duration,
        source_in=clip.source_in,
        source_out=clip.source_out,
        ffmpeg_bin=ffmpeg_bin,
    )
    if not report.silences:
        return [clip], 0

    kept_segments = compute_padded_speech_segments(
        report.speech_segments,
        clip_start=clip.source_in,
        clip_end=clip.source_out,
        padding=padding,
    )
    if not kept_segments:
        raise TimelineError(
            f"El clip '{clip_id}' resultó completamente silencioso con noise_db={noise_db}dB; "
            "no se modificó para evitar eliminarlo por completo."
        )

    existing_ids = {c.id for c in project.video_track}
    new_clips: list[VideoClip] = []
    for seg_idx, seg in enumerate(kept_segments):
        if seg_idx == 0:
            cid = clip.id
        else:
            cid = _next_id("c", existing_ids)
            existing_ids.add(cid)
        seg_dur = seg.duration
        new_clips.append(
            VideoClip(
                id=cid,
                media_id=clip.media_id,
                source_in=seg.start,
                source_out=seg.end,
                fit_mode=clip.fit_mode,
                volume=clip.volume,
                muted=clip.muted,
                fade_in=min(clip.fade_in, seg_dur) if seg_idx == 0 else 0.0,
                fade_out=min(clip.fade_out, seg_dur) if seg_idx == len(kept_segments) - 1 else 0.0,
                transition_out=clip.transition_out if seg_idx == len(kept_segments) - 1 else None,
            )
        )

    project.video_track[idx : idx + 1] = new_clips
    _record_warnings(project, warnings_out)
    return new_clips, len(report.silences)


def update_clip(
    project: Project,
    clip_id: str,
    fit_mode: FitMode | None = None,
    volume: float | None = None,
    muted: bool | None = None,
    fade_in: float | None = None,
    fade_out: float | None = None,
) -> VideoClip:
    """Actualiza propiedades de encuadre, audio o fades de un clip existente."""
    idx = _find_clip_index(project, clip_id)
    clip = project.video_track[idx]
    if volume is not None and not (0.0 <= volume <= 2.0):
        raise TimelineError("El volumen debe estar entre 0.0 y 2.0.")

    new_fade_in = clip.fade_in if fade_in is None else fade_in
    new_fade_out = clip.fade_out if fade_out is None else fade_out
    if new_fade_in < 0 or new_fade_out < 0:
        raise TimelineError("Los valores de fade_in y fade_out no pueden ser negativos.")
    if new_fade_in + new_fade_out > clip.duration + 1e-6:
        raise TimelineError(
            f"Los fades ({new_fade_in:.2f}s + {new_fade_out:.2f}s) superan la duración del clip ({clip.duration:.2f}s)."
        )

    if fit_mode is not None:
        clip.fit_mode = fit_mode
    if volume is not None:
        clip.volume = volume
    if muted is not None:
        clip.muted = muted
    clip.fade_in = round(new_fade_in, 6)
    clip.fade_out = round(new_fade_out, 6)
    return clip


# --- Transiciones ---


def set_transition(
    project: Project,
    clip_id: str,
    transition_type: TransitionType = TransitionType.CROSSFADE,
    duration: float = DEFAULT_TRANSITION_DURATION,
) -> Transition:
    """Configura una transición saliente entre clip_id y el clip inmediatamente siguiente."""
    idx = _find_clip_index(project, clip_id)
    clips = project.video_track
    if idx >= len(clips) - 1:
        raise TimelineError(
            f"No se puede añadir una transición saliente al último clip ('{clip_id}')."
        )

    try:
        trans = Transition(type=transition_type, duration=round(duration, 6))
    except ValidationError as exc:
        raise TimelineError(f"Transición inválida: {exc}") from exc

    clip = clips[idx]
    next_clip = clips[idx + 1]
    prev_trans_dur = (
        clips[idx - 1].transition_out.duration
        if idx > 0 and clips[idx - 1].transition_out is not None
        else 0.0
    )
    next_out_dur = next_clip.transition_out.duration if next_clip.transition_out is not None else 0.0

    if trans.duration >= clip.duration - 1e-6:
        raise TimelineError(
            f"La duración de la transición ({trans.duration:.2f}s) debe ser menor que la duración "
            f"del clip '{clip.id}' ({clip.duration:.2f}s)."
        )
    if trans.duration >= next_clip.duration - 1e-6:
        raise TimelineError(
            f"La duración de la transición ({trans.duration:.2f}s) debe ser menor que la duración "
            f"del clip siguiente '{next_clip.id}' ({next_clip.duration:.2f}s)."
        )
    if prev_trans_dur + trans.duration >= clip.duration - 1e-6:
        raise TimelineError(
            f"La suma de transiciones en '{clip.id}' ({prev_trans_dur:.2f}s + {trans.duration:.2f}s) "
            f"debe ser menor que su duración ({clip.duration:.2f}s)."
        )
    if trans.duration + next_out_dur >= next_clip.duration - 1e-6:
        raise TimelineError(
            f"La suma de transiciones en '{next_clip.id}' ({trans.duration:.2f}s + {next_out_dur:.2f}s) "
            f"debe ser menor que su duración ({next_clip.duration:.2f}s)."
        )

    clip.transition_out = trans
    return trans


def remove_transition(project: Project, clip_id: str) -> None:
    """Elimina la transición saliente de un clip."""
    idx = _find_clip_index(project, clip_id)
    project.video_track[idx].transition_out = None


# --- Pista de audio secundaria (audio_track) ---


def add_audio_clip(
    project: Project,
    media_id: str,
    start_at: float = 0.0,
    source_in: float = 0.0,
    source_out: float | None = None,
    volume: float = 0.2,
    muted: bool = False,
    fade_in: float = 0.0,
    fade_out: float = 0.0,
    track: AudioTrackKind = AudioTrackKind.AUDIO,
    loop: bool = False,
) -> AudioClip:
    """Añade un clip a audio_track (música de fondo o narración) desde audio o video con audio."""
    asset = project.media.get(media_id)
    if asset is None:
        raise TimelineError(f"No existe ningún recurso multimedia con id '{media_id}'.")
    if asset.type == MediaType.IMAGE:
        raise TimelineError(f"El recurso '{media_id}' es una imagen y no tiene pista de audio.")
    if asset.type == MediaType.VIDEO and not asset.has_audio:
        raise TimelineError(f"El video '{media_id}' no contiene pista de audio.")
    if asset.duration is None or asset.duration <= 0:
        raise TimelineError(f"El recurso '{media_id}' no tiene una duración de audio válida.")

    clip_out = asset.duration if source_out is None else source_out
    if start_at < 0:
        raise TimelineError("start_at no puede ser negativo.")
    if source_in < 0:
        raise TimelineError("source_in no puede ser negativo.")
    if clip_out <= source_in:
        raise TimelineError(
            f"Rango de audio inválido: source_out ({clip_out}) debe ser mayor que source_in ({source_in})."
        )
    if clip_out > asset.duration + 1e-3:
        raise TimelineError(
            f"source_out ({clip_out:.3f}s) excede la duración del audio ({asset.duration:.3f}s)."
        )
    clip_out = min(clip_out, asset.duration)

    existing_ids = {item.id for item in project.audio_track}
    try:
        audio_clip = AudioClip(
            id=_next_id("a", existing_ids),
            media_id=media_id,
            track=track,
            start_at=round(start_at, 6),
            source_in=round(source_in, 6),
            source_out=round(clip_out, 6),
            volume=volume,
            muted=muted,
            loop=loop,
            fade_in=round(fade_in, 6),
            fade_out=round(fade_out, 6),
        )
    except ValidationError as exc:
        raise TimelineError(str(exc)) from exc

    project.audio_track.append(audio_clip)
    return audio_clip


def update_audio_clip(
    project: Project,
    audio_id: str,
    start_at: float | None = None,
    source_in: float | None = None,
    source_out: float | None = None,
    volume: float | None = None,
    muted: bool | None = None,
    fade_in: float | None = None,
    fade_out: float | None = None,
    track: AudioTrackKind | None = None,
    loop: bool | None = None,
) -> AudioClip:
    """Actualiza un clip existente en audio_track."""
    idx = _find_audio_index(project, audio_id)
    current = project.audio_track[idx]
    asset = project.media.get(current.media_id)
    if asset is None or asset.duration is None:
        raise TimelineError(f"El recurso '{current.media_id}' referenciado por '{audio_id}' no existe.")

    new_out = current.source_out if source_out is None else source_out
    if new_out > asset.duration + 1e-3:
        raise TimelineError(
            f"source_out ({new_out:.3f}s) excede la duración del audio ({asset.duration:.3f}s)."
        )
    new_out = min(new_out, asset.duration)

    try:
        updated = AudioClip(
            id=current.id,
            media_id=current.media_id,
            track=current.track if track is None else track,
            start_at=round(current.start_at if start_at is None else start_at, 6),
            source_in=round(current.source_in if source_in is None else source_in, 6),
            source_out=round(new_out, 6),
            volume=current.volume if volume is None else volume,
            muted=current.muted if muted is None else muted,
            loop=current.loop if loop is None else loop,
            fade_in=round(current.fade_in if fade_in is None else fade_in, 6),
            fade_out=round(current.fade_out if fade_out is None else fade_out, 6),
        )
    except ValidationError as exc:
        raise TimelineError(str(exc)) from exc

    project.audio_track[idx] = updated
    return updated


def remove_audio_clip(project: Project, audio_id: str) -> AudioClip:
    """Elimina un clip de audio_track sin alterar media ni archivos en disco."""
    idx = _find_audio_index(project, audio_id)
    return project.audio_track.pop(idx)


# --- Imágenes superpuestas (image_track) ---


def _find_image_overlay_index(project: Project, image_id: str) -> int:
    for idx, item in enumerate(project.image_track):
        if item.id == image_id:
            return idx
    raise TimelineError(f"No existe ninguna imagen superpuesta con id '{image_id}'.")


def add_image_overlay(
    project: Project,
    media_id: str,
    start: float,
    end: float,
    position: ImagePosition = ImagePosition.CENTER,
    x: float | None = None,
    y: float | None = None,
    scale: float = 0.35,
    opacity: float = 1.0,
) -> ImageOverlay:
    """Añade una imagen superpuesta (PNG/JPG/WebP) a image_track."""
    asset = project.media.get(media_id)
    if asset is None:
        raise TimelineError(f"No existe ningún recurso multimedia con id '{media_id}'.")
    if asset.type != MediaType.IMAGE:
        raise TimelineError(
            f"El recurso '{media_id}' es de tipo '{asset.type.value}'; image_track solo admite imágenes."
        )

    existing_ids = {item.id for item in project.image_track}
    try:
        overlay = ImageOverlay(
            id=_next_id("img", existing_ids),
            media_id=media_id,
            start=round(start, 6),
            end=round(end, 6),
            position=position,
            x=x,
            y=y,
            scale=scale,
            opacity=opacity,
        )
    except ValidationError as exc:
        raise TimelineError(str(exc)) from exc

    project.image_track.append(overlay)
    return overlay


def update_image_overlay(
    project: Project,
    image_id: str,
    start: float | None = None,
    end: float | None = None,
    position: ImagePosition | None = None,
    x: float | None = None,
    y: float | None = None,
    scale: float | None = None,
    opacity: float | None = None,
) -> ImageOverlay:
    """Actualiza una imagen superpuesta existente en image_track."""
    idx = _find_image_overlay_index(project, image_id)
    current = project.image_track[idx]
    new_pos = current.position if position is None else position
    new_x = current.x if x is None else x
    new_y = current.y if y is None else y
    if position is not None and position != ImagePosition.CUSTOM and x is None and y is None:
        new_x = None
        new_y = None

    try:
        updated = ImageOverlay(
            id=current.id,
            media_id=current.media_id,
            start=round(current.start if start is None else start, 6),
            end=round(current.end if end is None else end, 6),
            position=new_pos,
            x=new_x,
            y=new_y,
            scale=current.scale if scale is None else scale,
            opacity=current.opacity if opacity is None else opacity,
        )
    except ValidationError as exc:
        raise TimelineError(str(exc)) from exc

    project.image_track[idx] = updated
    return updated


def remove_image_overlay(project: Project, image_id: str) -> ImageOverlay:
    """Elimina una imagen superpuesta de image_track sin borrar el archivo original."""
    idx = _find_image_overlay_index(project, image_id)
    return project.image_track.pop(idx)


# --- Textos en pantalla (text_track) ---


def add_text(
    project: Project,
    text: str,
    start: float,
    end: float,
    position: TextPosition = TextPosition.TOP_SAFE,
    x: float | None = None,
    y: float | None = None,
    font: str = DEFAULT_FONT,
    size: int | None = None,
    color: str = "#FFFFFF",
    outline_color: str = "#000000",
    outline_width: float = 3.0,
    bg_color: str | None = None,
    bold: bool = True,
) -> TextOverlay:
    """Añade un overlay de texto a text_track."""
    existing_ids = {item.id for item in project.text_track}
    try:
        style = TextStyle(
            font=font,
            size=size,
            color=color,
            outline_color=outline_color,
            outline_width=outline_width,
            bg_color=bg_color,
            bold=bold,
        )
        overlay = TextOverlay(
            id=_next_id("t", existing_ids),
            text=text,
            start=round(start, 6),
            end=round(end, 6),
            position=position,
            x=x,
            y=y,
            style=style,
        )
    except ValidationError as exc:
        raise TimelineError(str(exc)) from exc

    project.text_track.append(overlay)
    return overlay


def update_text(
    project: Project,
    text_id: str,
    text: str | None = None,
    start: float | None = None,
    end: float | None = None,
    position: TextPosition | None = None,
    x: float | None = None,
    y: float | None = None,
    font: str | None = None,
    size: int | None = None,
    color: str | None = None,
    outline_color: str | None = None,
    outline_width: float | None = None,
    bg_color: str | None = None,
    clear_bg_color: bool = False,
    bold: bool | None = None,
) -> TextOverlay:
    """Actualiza un overlay de texto existente en text_track."""
    idx = _find_text_index(project, text_id)
    current = project.text_track[idx]
    cur_style = current.style

    target_pos = current.position if position is None else position
    target_x = current.x if x is None else x
    target_y = current.y if y is None else y
    if position is not None and position != TextPosition.CUSTOM and x is None and y is None:
        target_x = None
        target_y = None

    target_bg = None if clear_bg_color else (cur_style.bg_color if bg_color is None else bg_color)

    try:
        new_style = TextStyle(
            font=cur_style.font if font is None else font,
            size=cur_style.size if size is None else size,
            color=cur_style.color if color is None else color,
            outline_color=cur_style.outline_color if outline_color is None else outline_color,
            outline_width=cur_style.outline_width if outline_width is None else outline_width,
            bg_color=target_bg,
            bold=cur_style.bold if bold is None else bold,
        )
        updated = TextOverlay(
            id=current.id,
            text=current.text if text is None else text,
            start=round(current.start if start is None else start, 6),
            end=round(current.end if end is None else end, 6),
            position=target_pos,
            x=target_x,
            y=target_y,
            style=new_style,
        )
    except ValidationError as exc:
        raise TimelineError(str(exc)) from exc

    project.text_track[idx] = updated
    return updated


def remove_text(project: Project, text_id: str) -> TextOverlay:
    """Elimina un texto de text_track."""
    idx = _find_text_index(project, text_id)
    return project.text_track.pop(idx)


# --- Subtítulos (SRT y configuración ASS) ---


def import_srt_content(project: Project, content: str, append: bool = False) -> list[SubtitleItem]:
    """Importa subtítulos desde texto .srt validando formato con parse_srt."""
    parsed = parse_srt(content)
    if not append:
        project.subtitles.items = parsed
        return list(parsed)

    existing_ids = {item.id for item in project.subtitles.items}
    added: list[SubtitleItem] = []
    for item in parsed:
        new_id = _next_id("s", existing_ids)
        existing_ids.add(new_id)
        cloned = item.model_copy(update={"id": new_id})
        project.subtitles.items.append(cloned)
        added.append(cloned)
    project.subtitles.items.sort(key=lambda s: (s.start, s.end, s.id))
    return added


def import_srt(project: Project, srt_path: Path, append: bool = False) -> list[SubtitleItem]:
    """Importa subtítulos desde un archivo .srt local de forma no destructiva."""
    path = Path(srt_path)
    if not path.is_file():
        raise TimelineError(f"No se encontró el archivo de subtítulos: {path}")
    try:
        content = path.read_text(encoding="utf-8")
    except OSError as exc:
        raise TimelineError(f"No se pudo leer el archivo SRT '{path}': {exc}") from exc

    return import_srt_content(project, content, append=append)


def export_srt(project: Project, srt_path: Path) -> Path:
    """Exporta los subtítulos actuales del proyecto a un archivo .srt."""
    path = Path(srt_path).resolve()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(format_srt(project.subtitles.items), encoding="utf-8", newline="\n")
    return path


def set_subtitles(project: Project, items: list[dict[str, Any]]) -> list[SubtitleItem]:
    """Reemplaza la lista completa de subtítulos validando cada bloque."""
    new_items: list[SubtitleItem] = []
    existing_ids: set[str] = set()
    for raw in items:
        sub_id = str(raw.get("id") or _next_id("s", existing_ids))
        if sub_id in existing_ids:
            sub_id = _next_id("s", existing_ids)
        existing_ids.add(sub_id)
        try:
            item = SubtitleItem(
                id=sub_id,
                start=round(float(raw["start"]), 6),
                end=round(float(raw["end"]), 6),
                text=str(raw["text"]),
            )
        except (KeyError, TypeError, ValueError, ValidationError) as exc:
            raise TimelineError(f"Bloque de subtítulo inválido: {exc}") from exc
        new_items.append(item)

    new_items.sort(key=lambda s: (s.start, s.end, s.id))
    project.subtitles.items = new_items
    return list(new_items)


def add_subtitle(project: Project, start: float, end: float, text: str) -> SubtitleItem:
    """Añade un bloque individual de subtítulo."""
    existing_ids = {item.id for item in project.subtitles.items}
    try:
        item = SubtitleItem(
            id=_next_id("s", existing_ids),
            start=round(start, 6),
            end=round(end, 6),
            text=text,
        )
    except ValidationError as exc:
        raise TimelineError(str(exc)) from exc

    project.subtitles.items.append(item)
    project.subtitles.items.sort(key=lambda s: (s.start, s.end, s.id))
    return item


def update_subtitle(
    project: Project,
    subtitle_id: str,
    start: float | None = None,
    end: float | None = None,
    text: str | None = None,
) -> SubtitleItem:
    """Edita un bloque de subtítulo existente."""
    idx = _find_subtitle_index(project, subtitle_id)
    current = project.subtitles.items[idx]
    try:
        updated = SubtitleItem(
            id=current.id,
            start=round(current.start if start is None else start, 6),
            end=round(current.end if end is None else end, 6),
            text=current.text if text is None else text,
        )
    except ValidationError as exc:
        raise TimelineError(str(exc)) from exc

    project.subtitles.items[idx] = updated
    project.subtitles.items.sort(key=lambda s: (s.start, s.end, s.id))
    return updated


def remove_subtitle(project: Project, subtitle_id: str) -> SubtitleItem:
    """Elimina un bloque de subtítulo."""
    idx = _find_subtitle_index(project, subtitle_id)
    return project.subtitles.items.pop(idx)


def set_subtitle_style(
    project: Project,
    style_preset: SubtitleStylePreset | None = None,
    burn_in: bool | None = None,
    font: str | None = None,
    position: TextPosition | None = None,
    x: float | None = None,
    y: float | None = None,
) -> None:
    """Actualiza el preset visual, fuente, burn_in o posición global de los subtítulos."""
    if font is not None and not font.strip():
        raise TimelineError("El nombre de la fuente no puede estar vacío.")

    next_position = project.subtitles.position
    next_x = project.subtitles.x
    next_y = project.subtitles.y

    if x is not None or y is not None:
        if x is None or y is None:
            raise TimelineError(
                "Si indicas coordenadas personalizadas de subtítulos, debes proporcionar tanto 'x' como 'y'."
            )
        if not (0.0 <= x <= 1.0) or not (0.0 <= y <= 1.0):
            raise TimelineError("Las coordenadas 'x' e 'y' de subtítulos deben estar entre 0.0 y 1.0.")
        next_position = TextPosition.CUSTOM
        next_x = round(float(x), 4)
        next_y = round(float(y), 4)
    elif position is not None:
        if position == TextPosition.CUSTOM:
            if next_x is None or next_y is None:
                raise TimelineError(
                    "La posición 'custom' de subtítulos requiere coordenadas 'x' e 'y' entre 0.0 y 1.0."
                )
            next_position = TextPosition.CUSTOM
        else:
            next_position = position
            next_x = None
            next_y = None

    if style_preset is not None:
        project.subtitles.style_preset = style_preset
    if burn_in is not None:
        project.subtitles.burn_in = burn_in
    if font is not None:
        project.subtitles.font = font.strip()
    project.subtitles.position = next_position
    project.subtitles.x = next_x
    project.subtitles.y = next_y


# --- Resumen del proyecto ---


def get_project_summary(project: Project) -> dict[str, Any]:
    """Devuelve un resumen estructurado del proyecto, pistas y timeline calculado."""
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
        "audio_clip_count": len(project.audio_track),
        "music_clip_count": sum(1 for a in project.audio_track if a.track == AudioTrackKind.MUSIC),
        "image_overlay_count": len(project.image_track),
        "text_count": len(project.text_track),
        "subtitle_count": len(project.subtitles.items),
        "subtitle_style": project.subtitles.style_preset.value,
        "subtitle_burn_in": project.subtitles.burn_in,
        "subtitle_position": project.subtitles.position.value,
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
                "fade_in": s.fade_in,
                "fade_out": s.fade_out,
                "transition_out": (
                    {
                        "type": s.transition_out_type.value,
                        "duration": s.transition_out_duration,
                    }
                    if s.transition_out_type is not None
                    else None
                ),
            }
            for s in slots
        ],
    }
