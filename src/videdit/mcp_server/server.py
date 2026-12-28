"""Servidor MCP (FastMCP sobre stdio) para operar videdit directamente desde Google Antigravity."""

from pathlib import Path
from typing import Any

from mcp.server.mcpserver import MCPServer

from videdit.core.editor import (
    add_audio_clip as core_add_audio_clip,
    add_clip as core_add_clip,
    add_image_overlay as core_add_image_overlay,
    add_subtitle as core_add_subtitle,
    add_text as core_add_text,
    export_srt as core_export_srt,
    get_project_summary as core_get_project_summary,
    import_media as core_import_media,
    import_srt as core_import_srt,
    move_clip as core_move_clip,
    remove_audio_clip as core_remove_audio_clip,
    remove_clip as core_remove_clip,
    remove_clip_silences as core_remove_clip_silences,
    remove_image_overlay as core_remove_image_overlay,
    remove_subtitle as core_remove_subtitle,
    remove_text as core_remove_text,
    remove_transition as core_remove_transition,
    set_project_preset as core_set_project_preset,
    set_subtitle_style as core_set_subtitle_style,
    set_subtitles as core_set_subtitles,
    set_transition as core_set_transition,
    split_clip as core_split_clip,
    trim_clip as core_trim_clip,
    update_audio_clip as core_update_audio_clip,
    update_clip as core_update_clip,
    update_image_overlay as core_update_image_overlay,
    update_subtitle as core_update_subtitle,
    update_text as core_update_text,
)
from videdit.core.history import ProjectSession
from videdit.core.templates import (
    apply_style_template as core_apply_style_template,
    delete_style_template as core_delete_style_template,
    list_style_templates as core_list_style_templates,
    save_style_template as core_save_style_template,
)
from videdit.exceptions import VidEditError
from videdit.mcp_server.jobs import RenderJobManager
from videdit.media.fonts import list_available_fonts
from videdit.media.preview import render_preview_frame as core_render_preview_frame
from videdit.media.probe import probe_media
from videdit.media.renderer import render_project
from videdit.media.silence import detect_silences as core_detect_silences
from videdit.media.transcribe import generate_auto_subtitles as core_generate_auto_subtitles
from videdit.server.app import build_editor_state_payload, default_ui_html_path
from videdit.server.runner import LocalMediaServer
from videdit.models.presets import (
    DEFAULT_FONT,
    DEFAULT_TRANSITION_DURATION,
    AudioTrackKind,
    FitMode,
    ImagePosition,
    ProjectPreset,
    RenderQuality,
    SubtitleStylePreset,
    TextPosition,
    TransitionType,
)


def create_mcp_server(
    session: ProjectSession | None = None,
    job_manager: RenderJobManager | None = None,
) -> MCPServer:
    """Construye y devuelve la instancia configurada de MCPServer con todas las herramientas."""
    mcp = MCPServer("local-video-editor")
    sess = session or ProjectSession()
    jobs = job_manager or RenderJobManager()
    media_server = LocalMediaServer(sess, jobs)
    editor_app_uri = "ui://videdit/editor.html"

    def _ok(
        project_path: Path | None = None,
        warnings: list[str] | None = None,
        include_summary: bool = True,
        **extra: Any,
    ) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "ok": True,
            "warnings": warnings or [],
            "can_undo": sess.history.can_undo,
            "can_redo": sess.history.can_redo,
        }
        if project_path is not None:
            payload["project_path"] = str(project_path)
        payload.update(extra)
        if include_summary and sess.project is not None:
            payload["summary"] = core_get_project_summary(sess.project)
        return payload

    def _err(exc: Exception) -> dict[str, Any]:
        return {"ok": False, "error": str(exc)}

    def _parse_enum(enum_cls: type, value: str, label: str):
        try:
            return enum_cls(value)
        except ValueError as exc:
            valid = ", ".join(e.value for e in enum_cls)
            raise VidEditError(f"Valor inválido para {label} ('{value}'). Opciones: {valid}.") from exc

    # --- Proyecto e historial ---

    @mcp.tool()
    def create_project(
        project_path: str,
        preset: str = ProjectPreset.YOUTUBE_1080P.value,
        name: str | None = None,
        fps: int = 30,
    ) -> dict[str, Any]:
        """Crea un nuevo proyecto (project.json) con preset youtube_1080p o instagram_reels y lo activa en sesión."""
        try:
            p_enum = _parse_enum(ProjectPreset, preset, "preset")
            path, _ = sess.create(Path(project_path), preset=p_enum, name=name, fps=fps)
            return _ok(project_path=path)
        except VidEditError as exc:
            return _err(exc)

    @mcp.tool()
    def open_project(project_path: str) -> dict[str, Any]:
        """Abre un archivo project.json existente y lo activa en la sesión actual."""
        try:
            path, _ = sess.open(Path(project_path))
            return _ok(project_path=path)
        except VidEditError as exc:
            return _err(exc)

    @mcp.tool()
    def get_project_summary(project_path: str | None = None) -> dict[str, Any]:
        """Devuelve el resumen estructurado del proyecto activo (o del project_path indicado)."""
        try:
            path, _ = sess.resolve(project_path)
            return _ok(project_path=path)
        except VidEditError as exc:
            return _err(exc)

    @mcp.tool()
    def set_project_preset(
        preset: str,
        fps: int | None = None,
        project_path: str | None = None,
    ) -> dict[str, Any]:
        """Cambia el preset del proyecto (youtube_1080p o instagram_reels) preservando media y pistas."""
        try:
            p_enum = _parse_enum(ProjectPreset, preset, "preset")
            _, warnings, path, _ = sess.mutate(
                project_path,
                lambda proj, _p, _w: core_set_project_preset(proj, p_enum, fps=fps),
            )
            return _ok(project_path=path, warnings=warnings)
        except VidEditError as exc:
            return _err(exc)

    @mcp.tool()
    def undo(project_path: str | None = None) -> dict[str, Any]:
        """Deshace el último cambio realizado sobre el proyecto activo y guarda project.json."""
        try:
            path, _ = sess.undo(project_path)
            return _ok(project_path=path)
        except VidEditError as exc:
            return _err(exc)

    @mcp.tool()
    def redo(project_path: str | None = None) -> dict[str, Any]:
        """Rehace el último cambio deshecho sobre el proyecto activo y guarda project.json."""
        try:
            path, _ = sess.redo(project_path)
            return _ok(project_path=path)
        except VidEditError as exc:
            return _err(exc)

    @mcp.tool()
    def list_fonts(project_path: str | None = None) -> dict[str, Any]:
        """Lista las fuentes disponibles en el sistema y en la carpeta fonts/ opcional."""
        try:
            ref_path = Path(project_path) if project_path else sess.project_path
            fonts = list_available_fonts(ref_path)
            return _ok(project_path=ref_path, include_summary=False, fonts=fonts)
        except VidEditError as exc:
            return _err(exc)

    # --- Media ---

    @mcp.tool()
    def inspect_media(file_path: str) -> dict[str, Any]:
        """Inspecciona metadatos reales (tipo, duración, resolución, fps, audio, rotación) con ffprobe."""
        try:
            asset = probe_media(Path(file_path))
            return _ok(include_summary=False, media=asset.model_dump(mode="json"))
        except VidEditError as exc:
            return _err(exc)

    @mcp.tool()
    def import_media(file_path: str, project_path: str | None = None) -> dict[str, Any]:
        """Importa un archivo multimedia (video, imagen o audio) al proyecto sin modificar el original."""
        try:
            (media_id, asset, created), warnings, path, _ = sess.mutate(
                project_path,
                lambda proj, p, _w: core_import_media(proj, p, Path(file_path)),
            )
            return _ok(
                project_path=path,
                warnings=warnings,
                media_id=media_id,
                created=created,
                media=asset.model_dump(mode="json"),
            )
        except VidEditError as exc:
            return _err(exc)

    @mcp.tool()
    def list_media(project_path: str | None = None) -> dict[str, Any]:
        """Lista todos los recursos multimedia importados en el proyecto."""
        try:
            path, proj = sess.resolve(project_path)
            items = {mid: asset.model_dump(mode="json") for mid, asset in proj.media.items()}
            return _ok(project_path=path, include_summary=False, media=items)
        except VidEditError as exc:
            return _err(exc)

    # --- Clips (video_track) ---

    @mcp.tool()
    def add_clip(
        media_id: str,
        source_in: float = 0.0,
        source_out: float | None = None,
        duration: float | None = None,
        fit_mode: str = FitMode.COVER.value,
        volume: float = 1.0,
        muted: bool = False,
        fade_in: float = 0.0,
        fade_out: float = 0.0,
        index: int | None = None,
        project_path: str | None = None,
    ) -> dict[str, Any]:
        """Añade un clip de video o imagen a video_track."""
        try:
            fit_enum = _parse_enum(FitMode, fit_mode, "fit_mode")
            clip, warnings, path, _ = sess.mutate(
                project_path,
                lambda proj, _p, w: core_add_clip(
                    proj,
                    media_id=media_id,
                    source_in=source_in,
                    source_out=source_out,
                    duration=duration,
                    fit_mode=fit_enum,
                    volume=volume,
                    muted=muted,
                    fade_in=fade_in,
                    fade_out=fade_out,
                    index=index,
                    warnings_out=w,
                ),
            )
            return _ok(project_path=path, warnings=warnings, clip=clip.model_dump(mode="json"))
        except VidEditError as exc:
            return _err(exc)

    @mcp.tool()
    def trim_clip(
        clip_id: str,
        source_in: float | None = None,
        source_out: float | None = None,
        project_path: str | None = None,
    ) -> dict[str, Any]:
        """Recorta source_in y/o source_out de un clip existente."""
        try:
            clip, warnings, path, _ = sess.mutate(
                project_path,
                lambda proj, _p, w: core_trim_clip(
                    proj, clip_id, source_in=source_in, source_out=source_out, warnings_out=w
                ),
            )
            return _ok(project_path=path, warnings=warnings, clip=clip.model_dump(mode="json"))
        except VidEditError as exc:
            return _err(exc)

    @mcp.tool()
    def split_clip(
        clip_id: str,
        at_seconds: float,
        project_path: str | None = None,
    ) -> dict[str, Any]:
        """Divide un clip en dos clips contiguos en el segundo relativo at_seconds."""
        try:
            (first, second), warnings, path, _ = sess.mutate(
                project_path,
                lambda proj, _p, w: core_split_clip(proj, clip_id, at_seconds=at_seconds, warnings_out=w),
            )
            return _ok(
                project_path=path,
                warnings=warnings,
                clips=[first.model_dump(mode="json"), second.model_dump(mode="json")],
            )
        except VidEditError as exc:
            return _err(exc)

    @mcp.tool()
    def move_clip(
        clip_id: str,
        to_index: int,
        project_path: str | None = None,
    ) -> dict[str, Any]:
        """Mueve un clip a una nueva posición (0..N-1) dentro de video_track."""
        try:
            _, warnings, path, _ = sess.mutate(
                project_path,
                lambda proj, _p, w: core_move_clip(proj, clip_id, to_index=to_index, warnings_out=w),
            )
            return _ok(project_path=path, warnings=warnings)
        except VidEditError as exc:
            return _err(exc)

    @mcp.tool()
    def update_clip(
        clip_id: str,
        fit_mode: str | None = None,
        volume: float | None = None,
        muted: bool | None = None,
        fade_in: float | None = None,
        fade_out: float | None = None,
        project_path: str | None = None,
    ) -> dict[str, Any]:
        """Actualiza encuadre, volumen, silencio o fades de un clip existente."""
        try:
            fit_enum = _parse_enum(FitMode, fit_mode, "fit_mode") if fit_mode is not None else None
            clip, warnings, path, _ = sess.mutate(
                project_path,
                lambda proj, _p, _w: core_update_clip(
                    proj,
                    clip_id,
                    fit_mode=fit_enum,
                    volume=volume,
                    muted=muted,
                    fade_in=fade_in,
                    fade_out=fade_out,
                ),
            )
            return _ok(project_path=path, warnings=warnings, clip=clip.model_dump(mode="json"))
        except VidEditError as exc:
            return _err(exc)

    @mcp.tool()
    def remove_clip(clip_id: str, project_path: str | None = None) -> dict[str, Any]:
        """Elimina un clip de video_track sin borrar el recurso de media ni el archivo original."""
        try:
            removed, warnings, path, _ = sess.mutate(
                project_path,
                lambda proj, _p, w: core_remove_clip(proj, clip_id, warnings_out=w),
            )
            return _ok(project_path=path, warnings=warnings, removed=removed.model_dump(mode="json"))
        except VidEditError as exc:
            return _err(exc)

    # --- Transiciones ---

    @mcp.tool()
    def set_transition(
        clip_id: str,
        transition_type: str = TransitionType.CROSSFADE.value,
        duration: float = DEFAULT_TRANSITION_DURATION,
        project_path: str | None = None,
    ) -> dict[str, Any]:
        """Asigna una transición saliente (crossfade, fade_black, slide_left/right, wipe_left/right) a un clip."""
        try:
            t_enum = _parse_enum(TransitionType, transition_type, "transition_type")
            trans, warnings, path, _ = sess.mutate(
                project_path,
                lambda proj, _p, _w: core_set_transition(
                    proj, clip_id, transition_type=t_enum, duration=duration
                ),
            )
            return _ok(project_path=path, warnings=warnings, transition=trans.model_dump(mode="json"))
        except VidEditError as exc:
            return _err(exc)

    @mcp.tool()
    def remove_transition(clip_id: str, project_path: str | None = None) -> dict[str, Any]:
        """Elimina la transición saliente de un clip."""
        try:
            _, warnings, path, _ = sess.mutate(
                project_path,
                lambda proj, _p, _w: core_remove_transition(proj, clip_id),
            )
            return _ok(project_path=path, warnings=warnings)
        except VidEditError as exc:
            return _err(exc)

    # --- Audio secundario (audio_track) ---

    @mcp.tool()
    def add_audio_clip(
        media_id: str,
        start_at: float = 0.0,
        source_in: float = 0.0,
        source_out: float | None = None,
        volume: float = 0.2,
        muted: bool = False,
        fade_in: float = 0.0,
        fade_out: float = 0.0,
        track: str = AudioTrackKind.AUDIO.value,
        loop: bool = False,
        project_path: str | None = None,
    ) -> dict[str, Any]:
        """Añade narración/efectos (track='audio') o música de fondo (track='music', opcional loop=True) a audio_track."""
        try:
            track_enum = _parse_enum(AudioTrackKind, track, "track")
            ac, warnings, path, _ = sess.mutate(
                project_path,
                lambda proj, _p, _w: core_add_audio_clip(
                    proj,
                    media_id=media_id,
                    track=track_enum,
                    start_at=start_at,
                    source_in=source_in,
                    source_out=source_out,
                    volume=volume,
                    muted=muted,
                    loop=loop,
                    fade_in=fade_in,
                    fade_out=fade_out,
                ),
            )
            return _ok(project_path=path, warnings=warnings, audio_clip=ac.model_dump(mode="json"))
        except VidEditError as exc:
            return _err(exc)

    @mcp.tool()
    def update_audio_clip(
        audio_id: str,
        start_at: float | None = None,
        source_in: float | None = None,
        source_out: float | None = None,
        volume: float | None = None,
        muted: bool | None = None,
        fade_in: float | None = None,
        fade_out: float | None = None,
        track: str | None = None,
        loop: bool | None = None,
        project_path: str | None = None,
    ) -> dict[str, Any]:
        """Actualiza un clip existente en audio_track (incluyendo track='audio'|'music' y loop)."""
        try:
            track_enum = _parse_enum(AudioTrackKind, track, "track") if track is not None else None
            ac, warnings, path, _ = sess.mutate(
                project_path,
                lambda proj, _p, _w: core_update_audio_clip(
                    proj,
                    audio_id,
                    track=track_enum,
                    start_at=start_at,
                    source_in=source_in,
                    source_out=source_out,
                    volume=volume,
                    muted=muted,
                    loop=loop,
                    fade_in=fade_in,
                    fade_out=fade_out,
                ),
            )
            return _ok(project_path=path, warnings=warnings, audio_clip=ac.model_dump(mode="json"))
        except VidEditError as exc:
            return _err(exc)

    @mcp.tool()
    def remove_audio_clip(audio_id: str, project_path: str | None = None) -> dict[str, Any]:
        """Elimina un clip de audio_track."""
        try:
            removed, warnings, path, _ = sess.mutate(
                project_path,
                lambda proj, _p, _w: core_remove_audio_clip(proj, audio_id),
            )
            return _ok(project_path=path, warnings=warnings, removed=removed.model_dump(mode="json"))
        except VidEditError as exc:
            return _err(exc)

    @mcp.tool()
    def list_audio_clips(project_path: str | None = None) -> dict[str, Any]:
        """Lista los clips configurados en audio_track (audio y música)."""
        try:
            path, proj = sess.resolve(project_path)
            return _ok(
                project_path=path,
                include_summary=False,
                audio_track=[a.model_dump(mode="json") for a in proj.audio_track],
            )
        except VidEditError as exc:
            return _err(exc)

    # --- Imágenes superpuestas (image_track) ---

    @mcp.tool()
    def add_image_overlay(
        media_id: str,
        start: float,
        end: float,
        position: str = ImagePosition.CENTER.value,
        x: float | None = None,
        y: float | None = None,
        scale: float = 0.35,
        opacity: float = 1.0,
        project_path: str | None = None,
    ) -> dict[str, Any]:
        """Superpone una imagen (PNG/JPG/WebP) encima del video en [start, end] respetando zonas seguras."""
        try:
            pos_enum = _parse_enum(ImagePosition, position, "position")
            ov, warnings, path, _ = sess.mutate(
                project_path,
                lambda proj, _p, _w: core_add_image_overlay(
                    proj,
                    media_id=media_id,
                    start=start,
                    end=end,
                    position=pos_enum,
                    x=x,
                    y=y,
                    scale=scale,
                    opacity=opacity,
                ),
            )
            return _ok(project_path=path, warnings=warnings, image_overlay=ov.model_dump(mode="json"))
        except VidEditError as exc:
            return _err(exc)

    @mcp.tool()
    def update_image_overlay(
        image_id: str,
        start: float | None = None,
        end: float | None = None,
        position: str | None = None,
        x: float | None = None,
        y: float | None = None,
        scale: float | None = None,
        opacity: float | None = None,
        project_path: str | None = None,
    ) -> dict[str, Any]:
        """Actualiza una imagen superpuesta existente en image_track."""
        try:
            pos_enum = _parse_enum(ImagePosition, position, "position") if position is not None else None
            ov, warnings, path, _ = sess.mutate(
                project_path,
                lambda proj, _p, _w: core_update_image_overlay(
                    proj,
                    image_id,
                    start=start,
                    end=end,
                    position=pos_enum,
                    x=x,
                    y=y,
                    scale=scale,
                    opacity=opacity,
                ),
            )
            return _ok(project_path=path, warnings=warnings, image_overlay=ov.model_dump(mode="json"))
        except VidEditError as exc:
            return _err(exc)

    @mcp.tool()
    def remove_image_overlay(image_id: str, project_path: str | None = None) -> dict[str, Any]:
        """Elimina una imagen superpuesta de image_track."""
        try:
            removed, warnings, path, _ = sess.mutate(
                project_path,
                lambda proj, _p, _w: core_remove_image_overlay(proj, image_id),
            )
            return _ok(project_path=path, warnings=warnings, removed=removed.model_dump(mode="json"))
        except VidEditError as exc:
            return _err(exc)

    @mcp.tool()
    def list_image_overlays(project_path: str | None = None) -> dict[str, Any]:
        """Lista las imágenes superpuestas configuradas en image_track."""
        try:
            path, proj = sess.resolve(project_path)
            return _ok(
                project_path=path,
                include_summary=False,
                image_track=[img.model_dump(mode="json") for img in proj.image_track],
            )
        except VidEditError as exc:
            return _err(exc)

    # --- Textos en pantalla (text_track) ---

    @mcp.tool()
    def add_text(
        text: str,
        start: float,
        end: float,
        position: str = TextPosition.TOP_SAFE.value,
        x: float | None = None,
        y: float | None = None,
        font: str = DEFAULT_FONT,
        size: int | None = None,
        color: str = "#FFFFFF",
        outline_color: str = "#000000",
        outline_width: float = 3.0,
        bg_color: str | None = None,
        bold: bool = True,
        project_path: str | None = None,
    ) -> dict[str, Any]:
        """Añade un título o rótulo en pantalla respetando zonas seguras."""
        try:
            pos_enum = _parse_enum(TextPosition, position, "position")
            ov, warnings, path, _ = sess.mutate(
                project_path,
                lambda proj, _p, _w: core_add_text(
                    proj,
                    text=text,
                    start=start,
                    end=end,
                    position=pos_enum,
                    x=x,
                    y=y,
                    font=font,
                    size=size,
                    color=color,
                    outline_color=outline_color,
                    outline_width=outline_width,
                    bg_color=bg_color,
                    bold=bold,
                ),
            )
            return _ok(project_path=path, warnings=warnings, text_overlay=ov.model_dump(mode="json"))
        except VidEditError as exc:
            return _err(exc)

    @mcp.tool()
    def update_text(
        text_id: str,
        text: str | None = None,
        start: float | None = None,
        end: float | None = None,
        position: str | None = None,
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
        project_path: str | None = None,
    ) -> dict[str, Any]:
        """Actualiza un texto existente en text_track."""
        try:
            pos_enum = _parse_enum(TextPosition, position, "position") if position is not None else None
            ov, warnings, path, _ = sess.mutate(
                project_path,
                lambda proj, _p, _w: core_update_text(
                    proj,
                    text_id,
                    text=text,
                    start=start,
                    end=end,
                    position=pos_enum,
                    x=x,
                    y=y,
                    font=font,
                    size=size,
                    color=color,
                    outline_color=outline_color,
                    outline_width=outline_width,
                    bg_color=bg_color,
                    clear_bg_color=clear_bg_color,
                    bold=bold,
                ),
            )
            return _ok(project_path=path, warnings=warnings, text_overlay=ov.model_dump(mode="json"))
        except VidEditError as exc:
            return _err(exc)

    @mcp.tool()
    def remove_text(text_id: str, project_path: str | None = None) -> dict[str, Any]:
        """Elimina un texto de text_track."""
        try:
            removed, warnings, path, _ = sess.mutate(
                project_path,
                lambda proj, _p, _w: core_remove_text(proj, text_id),
            )
            return _ok(project_path=path, warnings=warnings, removed=removed.model_dump(mode="json"))
        except VidEditError as exc:
            return _err(exc)

    @mcp.tool()
    def list_texts(project_path: str | None = None) -> dict[str, Any]:
        """Lista los textos configurados en text_track."""
        try:
            path, proj = sess.resolve(project_path)
            return _ok(
                project_path=path,
                include_summary=False,
                text_track=[t.model_dump(mode="json") for t in proj.text_track],
            )
        except VidEditError as exc:
            return _err(exc)

    # --- Subtítulos ---

    @mcp.tool()
    def import_srt(
        srt_path: str,
        append: bool = False,
        project_path: str | None = None,
    ) -> dict[str, Any]:
        """Importa subtítulos desde un archivo .srt local."""
        try:
            items, warnings, path, _ = sess.mutate(
                project_path,
                lambda proj, _p, _w: core_import_srt(proj, Path(srt_path), append=append),
            )
            return _ok(
                project_path=path,
                warnings=warnings,
                imported_count=len(items),
                subtitles=[s.model_dump(mode="json") for s in items],
            )
        except VidEditError as exc:
            return _err(exc)

    @mcp.tool()
    def export_srt(output_path: str, project_path: str | None = None) -> dict[str, Any]:
        """Exporta los subtítulos actuales del proyecto a un archivo .srt."""
        try:
            path, proj = sess.resolve(project_path)
            exported = core_export_srt(proj, Path(output_path))
            return _ok(
                project_path=path,
                include_summary=False,
                output_path=str(exported),
                count=len(proj.subtitles.items),
            )
        except VidEditError as exc:
            return _err(exc)

    @mcp.tool()
    def set_subtitles(
        items: list[dict[str, Any]],
        project_path: str | None = None,
    ) -> dict[str, Any]:
        """Reemplaza la lista completa de subtítulos (cada elemento requiere start, end y text)."""
        try:
            created, warnings, path, _ = sess.mutate(
                project_path,
                lambda proj, _p, _w: core_set_subtitles(proj, items),
            )
            return _ok(
                project_path=path,
                warnings=warnings,
                count=len(created),
                subtitles=[s.model_dump(mode="json") for s in created],
            )
        except VidEditError as exc:
            return _err(exc)

    @mcp.tool()
    def add_subtitle(
        start: float,
        end: float,
        text: str,
        project_path: str | None = None,
    ) -> dict[str, Any]:
        """Añade un bloque individual de subtítulo."""
        try:
            item, warnings, path, _ = sess.mutate(
                project_path,
                lambda proj, _p, _w: core_add_subtitle(proj, start=start, end=end, text=text),
            )
            return _ok(project_path=path, warnings=warnings, subtitle=item.model_dump(mode="json"))
        except VidEditError as exc:
            return _err(exc)

    @mcp.tool()
    def update_subtitle(
        subtitle_id: str,
        start: float | None = None,
        end: float | None = None,
        text: str | None = None,
        project_path: str | None = None,
    ) -> dict[str, Any]:
        """Actualiza un bloque de subtítulo existente."""
        try:
            item, warnings, path, _ = sess.mutate(
                project_path,
                lambda proj, _p, _w: core_update_subtitle(
                    proj, subtitle_id, start=start, end=end, text=text
                ),
            )
            return _ok(project_path=path, warnings=warnings, subtitle=item.model_dump(mode="json"))
        except VidEditError as exc:
            return _err(exc)

    @mcp.tool()
    def remove_subtitle(subtitle_id: str, project_path: str | None = None) -> dict[str, Any]:
        """Elimina un bloque de subtítulo."""
        try:
            removed, warnings, path, _ = sess.mutate(
                project_path,
                lambda proj, _p, _w: core_remove_subtitle(proj, subtitle_id),
            )
            return _ok(project_path=path, warnings=warnings, removed=removed.model_dump(mode="json"))
        except VidEditError as exc:
            return _err(exc)

    @mcp.tool()
    def set_subtitle_style(
        style_preset: str | None = None,
        burn_in: bool | None = None,
        font: str | None = None,
        position: str | None = None,
        x: float | None = None,
        y: float | None = None,
        project_path: str | None = None,
    ) -> dict[str, Any]:
        """Configura el preset visual (youtube_classic o reels_bold), fuente, burn_in y posición global (bottom_safe, lower_third, center, top_safe o custom con x/y en 0.0–1.0) de los subtítulos."""
        try:
            preset_enum = (
                _parse_enum(SubtitleStylePreset, style_preset, "style_preset")
                if style_preset is not None
                else None
            )
            pos_enum = (
                _parse_enum(TextPosition, position, "position")
                if position is not None
                else None
            )
            _, warnings, path, proj = sess.mutate(
                project_path,
                lambda p, _path, _w: core_set_subtitle_style(
                    p,
                    style_preset=preset_enum,
                    burn_in=burn_in,
                    font=font,
                    position=pos_enum,
                    x=x,
                    y=y,
                ),
            )
            return _ok(
                project_path=path,
                warnings=warnings,
                subtitles_config=proj.subtitles.model_dump(mode="json"),
            )
        except VidEditError as exc:
            return _err(exc)

    @mcp.tool()
    def list_subtitles(project_path: str | None = None) -> dict[str, Any]:
        """Lista la configuración y todos los bloques de subtítulos del proyecto."""
        try:
            path, proj = sess.resolve(project_path)
            return _ok(
                project_path=path,
                include_summary=False,
                subtitles=proj.subtitles.model_dump(mode="json"),
            )
        except VidEditError as exc:
            return _err(exc)

    # --- Previsualización y Render ---

    @mcp.tool()
    def render_preview_frame(
        at_seconds: float,
        output_path: str,
        project_path: str | None = None,
    ) -> dict[str, Any]:
        """Extrae un fotograma PNG/JPG en at_seconds (con encuadre, transiciones, textos y subtítulos) para verificación visual."""
        try:
            path, proj = sess.resolve(project_path)
            frame_path = core_render_preview_frame(
                project=proj,
                project_path=path,
                at_seconds=at_seconds,
                output_path=Path(output_path),
            )
            return _ok(
                project_path=path,
                include_summary=False,
                frame_path=str(frame_path),
                at_seconds=at_seconds,
                width=proj.settings.width,
                height=proj.settings.height,
            )
        except VidEditError as exc:
            return _err(exc)

    @mcp.tool()
    def render_video(
        output_path: str,
        quality: str = RenderQuality.STANDARD.value,
        background: bool = False,
        project_path: str | None = None,
    ) -> dict[str, Any]:
        """Renderiza el proyecto a MP4 (H.264+AAC). Con background=True devuelve un job_id para consultar con get_render_status."""
        try:
            q_enum = _parse_enum(RenderQuality, quality, "quality")
            path, proj = sess.resolve(project_path)
            if background:
                job = jobs.submit(
                    project=proj,
                    project_path=path,
                    output_path=Path(output_path),
                    quality=q_enum,
                )
                return _ok(project_path=path, include_summary=False, job=job.to_dict())

            result = render_project(
                project=proj,
                project_path=path,
                output_path=Path(output_path),
                quality=q_enum,
            )
            return _ok(
                project_path=path,
                include_summary=False,
                output_path=str(result.output_path),
                duration=result.duration,
                width=result.width,
                height=result.height,
                fps=result.fps,
            )
        except VidEditError as exc:
            return _err(exc)

    @mcp.tool()
    def get_render_status(job_id: str) -> dict[str, Any]:
        """Consulta el estado de un render lanzado con render_video(background=True)."""
        try:
            job = jobs.get(job_id)
            return _ok(include_summary=False, job=job.to_dict())
        except VidEditError as exc:
            return _err(exc)

    # --- Fase 5: Silencios, Auto-subtítulos locales y Plantillas de estilo ---

    @mcp.tool()
    def detect_silences(
        file_path: str,
        noise_db: float = -35.0,
        min_duration: float = 0.6,
    ) -> dict[str, Any]:
        """Detecta intervalos silenciosos y segmentos con sonido en un archivo multimedia usando FFmpeg silencedetect."""
        try:
            report = core_detect_silences(
                Path(file_path), noise_db=noise_db, min_duration=min_duration
            )
            return _ok(include_summary=False, report=report.to_dict())
        except VidEditError as exc:
            return _err(exc)

    @mcp.tool()
    def remove_clip_silences(
        clip_id: str,
        noise_db: float = -35.0,
        min_duration: float = 0.6,
        padding: float = 0.12,
        project_path: str | None = None,
    ) -> dict[str, Any]:
        """Recorta automáticamente los silencios largos de un clip en video_track dejando un margen natural (padding)."""
        try:
            (clips, silences_cut), warnings, path, _ = sess.mutate(
                project_path,
                lambda proj, p, w: core_remove_clip_silences(
                    proj,
                    p,
                    clip_id=clip_id,
                    noise_db=noise_db,
                    min_duration=min_duration,
                    padding=padding,
                    warnings_out=w,
                ),
            )
            return _ok(
                project_path=path,
                warnings=warnings,
                silences_cut=silences_cut,
                clips=[c.model_dump(mode="json") for c in clips],
            )
        except VidEditError as exc:
            return _err(exc)

    @mcp.tool()
    def auto_subtitles(
        media_id: str | None = None,
        model_size: str = "small",
        language: str | None = None,
        max_chars_per_line: int | None = None,
        append: bool = False,
        project_path: str | None = None,
    ) -> dict[str, Any]:
        """Transcribe localmente el audio del timeline (o de un media_id) con faster-whisper y genera subtítulos."""
        try:
            (items, detected_lang), warnings, path, _ = sess.mutate(
                project_path,
                lambda proj, p, _w: core_generate_auto_subtitles(
                    proj,
                    p,
                    media_id=media_id,
                    model_size=model_size,
                    language=language,
                    max_chars_per_line=max_chars_per_line,
                    append=append,
                ),
            )
            return _ok(
                project_path=path,
                warnings=warnings,
                detected_language=detected_lang,
                generated_count=len(items),
                subtitles=[s.model_dump(mode="json") for s in items],
            )
        except VidEditError as exc:
            return _err(exc)

    @mcp.tool()
    def save_style_template(
        name: str,
        description: str = "",
        project_path: str | None = None,
    ) -> dict[str, Any]:
        """Guarda el estilo actual del proyecto (subtítulos, textos, fuente, preset y transición) como plantilla reutilizable."""
        try:
            path, proj = sess.resolve(project_path)
            tpl = core_save_style_template(proj, name=name, description=description)
            return _ok(
                project_path=path,
                include_summary=False,
                template=tpl.model_dump(mode="json"),
            )
        except VidEditError as exc:
            return _err(exc)

    @mcp.tool()
    def list_style_templates() -> dict[str, Any]:
        """Lista todas las plantillas de estilo guardadas en ~/.videdit/templates.json."""
        try:
            templates = core_list_style_templates()
            return _ok(
                include_summary=False,
                templates=[t.model_dump(mode="json") for t in templates],
            )
        except VidEditError as exc:
            return _err(exc)

    @mcp.tool()
    def apply_style_template(
        name: str,
        apply_preset: bool = False,
        apply_to_existing_texts: bool = True,
        project_path: str | None = None,
    ) -> dict[str, Any]:
        """Aplica una plantilla de estilo guardada al proyecto activo."""
        try:
            tpl, warnings, path, _ = sess.mutate(
                project_path,
                lambda proj, _p, _w: core_apply_style_template(
                    proj,
                    name=name,
                    apply_preset=apply_preset,
                    apply_to_existing_texts=apply_to_existing_texts,
                ),
            )
            return _ok(
                project_path=path,
                warnings=warnings,
                template=tpl.model_dump(mode="json"),
            )
        except VidEditError as exc:
            return _err(exc)

    @mcp.tool()
    def delete_style_template(name: str) -> dict[str, Any]:
        """Elimina una plantilla de estilo guardada."""
        try:
            removed = core_delete_style_template(name)
            return _ok(include_summary=False, removed=removed.model_dump(mode="json"))
        except VidEditError as exc:
            return _err(exc)

    # --- MCP App: Interfaz Visual Ligera (Side Pane / Global) ---

    @mcp.resource(
        editor_app_uri,
        name="Editor visual videdit",
        mime_type="text/html;profile=mcp-app",
        meta={
            "ui": {
                "prefersBorder": False,
                "csp": {
                    "resourceDomains": [media_server.base_url],
                    "connectDomains": [media_server.base_url, media_server.ws_origin],
                },
            }
        },
    )
    def editor_ui_html() -> str:
        html_path = default_ui_html_path()
        if not html_path.is_file():
            return (
                "<!doctype html><html lang='es'><body>"
                "<h3>Interfaz visual no compilada</h3>"
                "<p>Ejecuta <code>npm run build</code> dentro de <code>ui/</code>.</p>"
                "</body></html>"
            )
        return html_path.read_text(encoding="utf-8")

    @mcp.tool(
        name="open_editor_ui",
        title="Editor de Video (videdit)",
        meta={
            "ui": {"resourceUri": editor_app_uri},
            "com.google.antigravity/ui": {
                "entrypoints": [
                    {
                        "type": "aux_pane",
                        "title": "Editor de Video",
                        "hideFloatingComposer": True,
                    },
                    {
                        "type": "global",
                        "title": "Editor de Video",
                    },
                ]
            },
        },
    )
    def open_editor_ui(project_path: str | None = None) -> dict[str, Any]:
        """Abre la interfaz visual ligera (reproductor + timeline de 4 carriles) en el Side Pane de Antigravity."""
        try:
            if project_path is not None:
                sess.resolve(project_path)
            media_url = media_server.ensure_started()
            payload = build_editor_state_payload(sess)
            payload["ok"] = True
            payload["media_server_url"] = media_url
            return payload
        except VidEditError as exc:
            return _err(exc)

    @mcp.tool(
        name="get_editor_state",
        meta={"ui": {"visibility": ["app"]}},
    )
    def get_editor_state() -> dict[str, Any]:
        """Herramienta interna de la MCP App para obtener el estado completo del proyecto."""
        media_url = media_server.ensure_started()
        payload = build_editor_state_payload(sess)
        payload["ok"] = True
        payload["media_server_url"] = media_url
        return payload

    return mcp


def main() -> None:
    """Arranca el servidor MCP de videdit sobre transporte stdio."""
    server = create_mcp_server()
    server.run(transport="stdio")


if __name__ == "__main__":
    main()
