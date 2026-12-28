"""Aplicación FastAPI local: API REST, streaming Range, miniaturas y sincronización WebSocket."""

import asyncio
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException, Request, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, HTMLResponse, Response
from pydantic import BaseModel

from videdit.core.editor import (
    add_audio_clip,
    add_clip,
    add_image_overlay,
    add_subtitle,
    add_text,
    export_srt,
    get_project_summary,
    import_media,
    import_srt,
    import_srt_content,
    move_clip,
    remove_audio_clip,
    remove_clip,
    remove_image_overlay,
    remove_subtitle,
    remove_text,
    remove_transition,
    set_project_preset,
    set_subtitle_style,
    set_transition,
    split_clip,
    trim_clip,
    update_audio_clip,
    update_clip,
    update_image_overlay,
    update_subtitle,
    update_text,
)
from videdit.core.history import ProjectSession
from videdit.core.srt import format_srt
from videdit.core.storage import load_project, resolve_media_path
from videdit.exceptions import TimelineError, VidEditError
from videdit.mcp_server.jobs import RenderJobManager
from videdit.media.fonts import list_available_fonts
from videdit.models.presets import (
    DEFAULT_FONT,
    DEFAULT_TRANSITION_DURATION,
    AudioTrackKind,
    FitMode,
    ImagePosition,
    MediaType,
    ProjectPreset,
    RenderQuality,
    SubtitleStylePreset,
    TextPosition,
    TransitionType,
)
from videdit.server.file_picker import pick_local_file
from videdit.server.streaming import build_range_response
from videdit.server.thumbnails import ThumbnailCache


def default_ui_html_path() -> Path:
    """Ruta al HTML single-file compilado de la interfaz ligera."""
    return Path(__file__).resolve().parents[1] / "ui_dist" / "index.html"


# --- Schemas de entrada REST ---


class PresetPayload(BaseModel):
    preset: ProjectPreset
    fps: int | None = None


class CreateProjectPayload(BaseModel):
    project_path: str
    preset: ProjectPreset = ProjectPreset.YOUTUBE_1080P
    name: str | None = None
    fps: int = 30


class OpenProjectPayload(BaseModel):
    project_path: str


class AddClipPayload(BaseModel):
    media_id: str
    source_in: float = 0.0
    source_out: float | None = None
    duration: float | None = None
    fit_mode: FitMode = FitMode.COVER
    volume: float = 1.0
    muted: bool = False
    fade_in: float = 0.0
    fade_out: float = 0.0
    index: int | None = None


class UpdateClipPayload(BaseModel):
    source_in: float | None = None
    source_out: float | None = None
    fit_mode: FitMode | None = None
    volume: float | None = None
    muted: bool | None = None
    fade_in: float | None = None
    fade_out: float | None = None


class SplitClipPayload(BaseModel):
    at_seconds: float


class MoveClipPayload(BaseModel):
    to_index: int


class TransitionPayload(BaseModel):
    type: TransitionType = TransitionType.CROSSFADE
    duration: float = DEFAULT_TRANSITION_DURATION


class AddAudioPayload(BaseModel):
    media_id: str
    track: AudioTrackKind = AudioTrackKind.AUDIO
    start_at: float = 0.0
    source_in: float = 0.0
    source_out: float | None = None
    volume: float = 0.2
    muted: bool = False
    loop: bool = False
    fade_in: float = 0.0
    fade_out: float = 0.0


class UpdateAudioPayload(BaseModel):
    track: AudioTrackKind | None = None
    start_at: float | None = None
    source_in: float | None = None
    source_out: float | None = None
    volume: float | None = None
    muted: bool | None = None
    loop: bool | None = None
    fade_in: float | None = None
    fade_out: float | None = None


class AddImagePayload(BaseModel):
    media_id: str
    start: float
    end: float
    position: ImagePosition = ImagePosition.CENTER
    x: float | None = None
    y: float | None = None
    scale: float = 0.35
    opacity: float = 1.0


class UpdateImagePayload(BaseModel):
    start: float | None = None
    end: float | None = None
    position: ImagePosition | None = None
    x: float | None = None
    y: float | None = None
    scale: float | None = None
    opacity: float | None = None


class AddTextPayload(BaseModel):
    text: str
    start: float
    end: float
    position: TextPosition = TextPosition.TOP_SAFE
    x: float | None = None
    y: float | None = None
    font: str = DEFAULT_FONT
    size: int | None = None
    color: str = "#FFFFFF"
    outline_color: str = "#000000"
    outline_width: float = 3.0
    bg_color: str | None = None
    bold: bool = True


class UpdateTextPayload(BaseModel):
    text: str | None = None
    start: float | None = None
    end: float | None = None
    position: TextPosition | None = None
    x: float | None = None
    y: float | None = None
    font: str | None = None
    size: int | None = None
    color: str | None = None
    outline_color: str | None = None
    outline_width: float | None = None
    bg_color: str | None = None
    clear_bg_color: bool = False
    bold: bool | None = None


class AddSubtitlePayload(BaseModel):
    start: float
    end: float
    text: str


class UpdateSubtitlePayload(BaseModel):
    start: float | None = None
    end: float | None = None
    text: str | None = None


class SubtitleStylePayload(BaseModel):
    style_preset: SubtitleStylePreset | None = None
    burn_in: bool | None = None
    font: str | None = None
    position: TextPosition | None = None
    x: float | None = None
    y: float | None = None


class RenderPayload(BaseModel):
    output_path: str
    quality: RenderQuality = RenderQuality.STANDARD


class ExportSrtPayload(BaseModel):
    output_path: str


class PickFilePayload(BaseModel):
    kind: str = "any"


class ImportMediaPayload(BaseModel):
    file_path: str
    target: str = "library"  # "library" | "video" | "audio" | "music" | "image"
    start_at: float = 0.0
    duration: float = 3.0
    volume: float | None = None
    loop: bool = False


class ImportSrtPayload(BaseModel):
    file_path: str | None = None
    content: str | None = None
    append: bool = False


class _WebSocketHub:
    def __init__(self) -> None:
        self._clients: set[WebSocket] = set()

    async def connect(self, ws: WebSocket) -> None:
        await ws.accept()
        self._clients.add(ws)

    def disconnect(self, ws: WebSocket) -> None:
        self._clients.discard(ws)

    async def broadcast(self, message: dict[str, Any]) -> None:
        stale: list[WebSocket] = []
        for ws in list(self._clients):
            try:
                await ws.send_json(message)
            except Exception:
                stale.append(ws)
        for ws in stale:
            self._clients.discard(ws)


def build_editor_state_payload(session: ProjectSession) -> dict[str, Any]:
    """Construye el payload unificado de estado para la UI (REST y MCP App)."""
    default_projects_dir = str(Path.home() / "videdit_projects")
    if session.project is None or session.project_path is None:
        return {
            "has_project": False,
            "project_path": None,
            "default_projects_dir": default_projects_dir,
            "project": None,
            "summary": None,
            "can_undo": False,
            "can_redo": False,
            "fonts": list_available_fonts(None),
        }

    return {
        "has_project": True,
        "project_path": str(session.project_path),
        "default_projects_dir": default_projects_dir,
        "project": session.project.model_dump(mode="json"),
        "summary": get_project_summary(session.project),
        "can_undo": session.history.can_undo,
        "can_redo": session.history.can_redo,
        "fonts": list_available_fonts(session.project_path),
    }


def create_web_app(
    session: ProjectSession,
    job_manager: RenderJobManager | None = None,
    ui_html_path: Path | None = None,
    thumb_cache: ThumbnailCache | None = None,
) -> FastAPI:
    """Crea la app FastAPI local enlazada a la sesión del proyecto."""
    jobs = job_manager or RenderJobManager()
    html_path = ui_html_path or default_ui_html_path()
    thumbs = thumb_cache or ThumbnailCache()
    hub = _WebSocketHub()
    last_known_stat: dict[str, tuple[int, int] | None] = {"value": None}

    def _current_file_sig() -> tuple[int, int] | None:
        if session.project_path is None or not session.project_path.is_file():
            return None
        st = session.project_path.stat()
        return (st.st_mtime_ns, st.st_size)

    def _sync_stat() -> None:
        last_known_stat["value"] = _current_file_sig()

    async def _watch_project_file() -> None:
        _sync_stat()
        while True:
            await asyncio.sleep(0.5)
            sig = _current_file_sig()
            if sig is not None and sig != last_known_stat["value"]:
                last_known_stat["value"] = sig
                if session.project_path is not None:
                    try:
                        session.project = load_project(session.project_path)
                        await hub.broadcast({"type": "project_updated"})
                    except VidEditError:
                        pass

    @asynccontextmanager
    async def lifespan(_app: FastAPI):
        task = asyncio.create_task(_watch_project_file())
        try:
            yield
        finally:
            task.cancel()
            try:
                await task
            except asyncio.CancelledError:
                pass

    app = FastAPI(title="videdit Local UI", lifespan=lifespan)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=["*"],
    )

    async def _notify_change(warnings: list[str] | None = None) -> dict[str, Any]:
        _sync_stat()
        await hub.broadcast({"type": "project_updated"})
        payload = build_editor_state_payload(session)
        payload["warnings"] = warnings or []
        return payload

    def _handle_error(exc: VidEditError) -> HTTPException:
        return HTTPException(status_code=400, detail=str(exc))

    def _add_media_to_target(
        proj,
        media_id: str,
        asset,
        target: str,
        start_at: float,
        duration: float,
        volume: float | None,
        loop: bool,
        warnings_out: list[str],
    ) -> None:
        norm_target = (target or "library").strip().lower()
        if norm_target == "library":
            return
        if norm_target == "video":
            if asset.type == MediaType.AUDIO:
                raise TimelineError(
                    "Un archivo de audio no puede añadirse a la pista de Video. Elige Audio o Música."
                )
            add_clip(
                proj,
                media_id=media_id,
                duration=duration if asset.type == MediaType.IMAGE else None,
                warnings_out=warnings_out,
            )
            return
        if norm_target in ("audio", "music"):
            if asset.type != MediaType.AUDIO:
                raise TimelineError(
                    "Solo archivos de audio (.mp3, .wav, .m4a, .aac, .ogg, .flac) pueden añadirse a Audio o Música."
                )
            track_kind = AudioTrackKind.MUSIC if norm_target == "music" else AudioTrackKind.AUDIO
            eff_vol = volume if volume is not None else (0.2 if track_kind == AudioTrackKind.MUSIC else 1.0)
            add_audio_clip(
                proj,
                media_id=media_id,
                track=track_kind,
                start_at=max(0.0, start_at),
                volume=eff_vol,
                loop=loop,
            )
            return
        if norm_target == "image":
            if asset.type != MediaType.IMAGE:
                raise TimelineError(
                    "Solo archivos de imagen (.png, .jpg, .webp) pueden añadirse a la pista de Imágenes."
                )
            start_s = max(0.0, start_at)
            dur_s = max(0.2, duration)
            add_image_overlay(
                proj,
                media_id=media_id,
                start=start_s,
                end=round(start_s + dur_s, 3),
            )
            return
        raise TimelineError(f"Destino de importación no soportado: '{target}'.")

    def _allocate_upload_path(project_path: Path, raw_filename: str) -> Path:
        safe_name = Path(raw_filename or "archivo").name.strip()
        if not safe_name or safe_name in (".", ".."):
            safe_name = "archivo"
        upload_dir = project_path.resolve().parent / "imported_media"
        upload_dir.mkdir(parents=True, exist_ok=True)
        candidate = upload_dir / safe_name
        if not candidate.exists():
            return candidate
        stem = candidate.stem
        suffix = candidate.suffix
        counter = 1
        while True:
            alt = upload_dir / f"{stem}_{counter}{suffix}"
            if not alt.exists():
                return alt
            counter += 1

    # --- UI HTML ---

    @app.get("/", response_class=HTMLResponse)
    def serve_ui() -> HTMLResponse:
        if not html_path.is_file():
            return HTMLResponse(
                "<html><body><h2>UI no compilada</h2>"
                "<p>Ejecuta <code>npm run build</code> en la carpeta <code>ui/</code>.</p></body></html>",
                status_code=503,
            )
        return HTMLResponse(html_path.read_text(encoding="utf-8"))

    # --- Estado y streaming ---

    @app.get("/api/project")
    def api_get_project() -> dict[str, Any]:
        return build_editor_state_payload(session)

    @app.get("/api/media/{media_id}")
    def api_stream_media(media_id: str, request: Request):
        if session.project is None or session.project_path is None:
            raise HTTPException(status_code=404, detail="No hay ningún proyecto abierto.")
        asset = session.project.media.get(media_id)
        if asset is None:
            raise HTTPException(status_code=404, detail=f"Recurso multimedia '{media_id}' no encontrado.")
        resolved = resolve_media_path(asset.path, session.project_path)
        return build_range_response(resolved, request)

    @app.get("/api/thumbnails/{media_id}")
    def api_get_thumbnail(media_id: str):
        if session.project is None or session.project_path is None:
            raise HTTPException(status_code=404, detail="No hay ningún proyecto abierto.")
        asset = session.project.media.get(media_id)
        if asset is None:
            raise HTTPException(status_code=404, detail=f"Recurso multimedia '{media_id}' no encontrado.")
        resolved = resolve_media_path(asset.path, session.project_path)
        try:
            thumb_path = thumbs.get_or_create(resolved, asset.type)
        except VidEditError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        return FileResponse(
            thumb_path,
            media_type="image/jpeg",
            headers={
                "Access-Control-Allow-Origin": "*",
                "Cross-Origin-Resource-Policy": "cross-origin",
            },
        )

    # --- Mutaciones del proyecto ---

    @app.post("/api/project/create")
    async def api_create_project(body: CreateProjectPayload) -> dict[str, Any]:
        if not body.project_path.strip():
            raise HTTPException(status_code=400, detail="La ruta del proyecto no puede estar vacía.")
        try:
            session.create(
                Path(body.project_path.strip()),
                preset=body.preset,
                name=body.name.strip() if body.name else None,
                fps=body.fps,
            )
            return await _notify_change()
        except VidEditError as exc:
            raise _handle_error(exc) from exc

    @app.post("/api/project/open")
    async def api_open_project(body: OpenProjectPayload) -> dict[str, Any]:
        if not body.project_path.strip():
            raise HTTPException(status_code=400, detail="La ruta del proyecto no puede estar vacía.")
        try:
            session.open(Path(body.project_path.strip()))
            return await _notify_change()
        except VidEditError as exc:
            raise _handle_error(exc) from exc

    @app.post("/api/project/preset")
    async def api_set_preset(body: PresetPayload) -> dict[str, Any]:
        try:
            _, warnings, _, _ = session.mutate(
                None, lambda proj, _p, _w: set_project_preset(proj, body.preset, fps=body.fps)
            )
            return await _notify_change(warnings)
        except VidEditError as exc:
            raise _handle_error(exc) from exc

    @app.post("/api/undo")
    async def api_undo() -> dict[str, Any]:
        try:
            session.undo()
            return await _notify_change()
        except VidEditError as exc:
            raise _handle_error(exc) from exc

    @app.post("/api/redo")
    async def api_redo() -> dict[str, Any]:
        try:
            session.redo()
            return await _notify_change()
        except VidEditError as exc:
            raise _handle_error(exc) from exc

    # --- Clips ---

    @app.post("/api/clips")
    async def api_add_clip(body: AddClipPayload) -> dict[str, Any]:
        try:
            _, warnings, _, _ = session.mutate(
                None,
                lambda proj, _p, w: add_clip(
                    proj,
                    media_id=body.media_id,
                    source_in=body.source_in,
                    source_out=body.source_out,
                    duration=body.duration,
                    fit_mode=body.fit_mode,
                    volume=body.volume,
                    muted=body.muted,
                    fade_in=body.fade_in,
                    fade_out=body.fade_out,
                    index=body.index,
                    warnings_out=w,
                ),
            )
            return await _notify_change(warnings)
        except VidEditError as exc:
            raise _handle_error(exc) from exc

    @app.patch("/api/clips/{clip_id}")
    async def api_update_clip(clip_id: str, body: UpdateClipPayload) -> dict[str, Any]:
        try:
            def _op(proj, _p, w):
                if body.source_in is not None or body.source_out is not None:
                    trim_clip(proj, clip_id, source_in=body.source_in, source_out=body.source_out, warnings_out=w)
                if any(v is not None for v in (body.fit_mode, body.volume, body.muted, body.fade_in, body.fade_out)):
                    update_clip(
                        proj,
                        clip_id,
                        fit_mode=body.fit_mode,
                        volume=body.volume,
                        muted=body.muted,
                        fade_in=body.fade_in,
                        fade_out=body.fade_out,
                    )

            _, warnings, _, _ = session.mutate(None, _op)
            return await _notify_change(warnings)
        except VidEditError as exc:
            raise _handle_error(exc) from exc

    @app.post("/api/clips/{clip_id}/split")
    async def api_split_clip(clip_id: str, body: SplitClipPayload) -> dict[str, Any]:
        try:
            _, warnings, _, _ = session.mutate(
                None, lambda proj, _p, w: split_clip(proj, clip_id, at_seconds=body.at_seconds, warnings_out=w)
            )
            return await _notify_change(warnings)
        except VidEditError as exc:
            raise _handle_error(exc) from exc

    @app.post("/api/clips/{clip_id}/move")
    async def api_move_clip(clip_id: str, body: MoveClipPayload) -> dict[str, Any]:
        try:
            _, warnings, _, _ = session.mutate(
                None, lambda proj, _p, w: move_clip(proj, clip_id, to_index=body.to_index, warnings_out=w)
            )
            return await _notify_change(warnings)
        except VidEditError as exc:
            raise _handle_error(exc) from exc

    @app.delete("/api/clips/{clip_id}")
    async def api_remove_clip(clip_id: str) -> dict[str, Any]:
        try:
            _, warnings, _, _ = session.mutate(
                None, lambda proj, _p, w: remove_clip(proj, clip_id, warnings_out=w)
            )
            return await _notify_change(warnings)
        except VidEditError as exc:
            raise _handle_error(exc) from exc

    # --- Transiciones ---

    @app.put("/api/clips/{clip_id}/transition")
    async def api_set_transition(clip_id: str, body: TransitionPayload) -> dict[str, Any]:
        try:
            _, warnings, _, _ = session.mutate(
                None,
                lambda proj, _p, _w: set_transition(
                    proj, clip_id, transition_type=body.type, duration=body.duration
                ),
            )
            return await _notify_change(warnings)
        except VidEditError as exc:
            raise _handle_error(exc) from exc

    @app.delete("/api/clips/{clip_id}/transition")
    async def api_remove_transition(clip_id: str) -> dict[str, Any]:
        try:
            _, warnings, _, _ = session.mutate(None, lambda proj, _p, _w: remove_transition(proj, clip_id))
            return await _notify_change(warnings)
        except VidEditError as exc:
            raise _handle_error(exc) from exc

    # --- Audio secundario ---

    @app.post("/api/audio")
    async def api_add_audio(body: AddAudioPayload) -> dict[str, Any]:
        try:
            _, warnings, _, _ = session.mutate(
                None,
                lambda proj, _p, _w: add_audio_clip(
                    proj,
                    media_id=body.media_id,
                    track=body.track,
                    start_at=body.start_at,
                    source_in=body.source_in,
                    source_out=body.source_out,
                    volume=body.volume,
                    muted=body.muted,
                    loop=body.loop,
                    fade_in=body.fade_in,
                    fade_out=body.fade_out,
                ),
            )
            return await _notify_change(warnings)
        except VidEditError as exc:
            raise _handle_error(exc) from exc

    @app.patch("/api/audio/{audio_id}")
    async def api_update_audio(audio_id: str, body: UpdateAudioPayload) -> dict[str, Any]:
        try:
            _, warnings, _, _ = session.mutate(
                None,
                lambda proj, _p, _w: update_audio_clip(
                    proj,
                    audio_id,
                    track=body.track,
                    start_at=body.start_at,
                    source_in=body.source_in,
                    source_out=body.source_out,
                    volume=body.volume,
                    muted=body.muted,
                    loop=body.loop,
                    fade_in=body.fade_in,
                    fade_out=body.fade_out,
                ),
            )
            return await _notify_change(warnings)
        except VidEditError as exc:
            raise _handle_error(exc) from exc

    @app.delete("/api/audio/{audio_id}")
    async def api_remove_audio(audio_id: str) -> dict[str, Any]:
        try:
            _, warnings, _, _ = session.mutate(None, lambda proj, _p, _w: remove_audio_clip(proj, audio_id))
            return await _notify_change(warnings)
        except VidEditError as exc:
            raise _handle_error(exc) from exc

    # --- Imágenes superpuestas (image_track) ---

    @app.post("/api/images")
    async def api_add_image(body: AddImagePayload) -> dict[str, Any]:
        try:
            _, warnings, _, _ = session.mutate(
                None,
                lambda proj, _p, _w: add_image_overlay(
                    proj,
                    media_id=body.media_id,
                    start=body.start,
                    end=body.end,
                    position=body.position,
                    x=body.x,
                    y=body.y,
                    scale=body.scale,
                    opacity=body.opacity,
                ),
            )
            return await _notify_change(warnings)
        except VidEditError as exc:
            raise _handle_error(exc) from exc

    @app.patch("/api/images/{image_id}")
    async def api_update_image(image_id: str, body: UpdateImagePayload) -> dict[str, Any]:
        try:
            _, warnings, _, _ = session.mutate(
                None,
                lambda proj, _p, _w: update_image_overlay(
                    proj,
                    image_id,
                    start=body.start,
                    end=body.end,
                    position=body.position,
                    x=body.x,
                    y=body.y,
                    scale=body.scale,
                    opacity=body.opacity,
                ),
            )
            return await _notify_change(warnings)
        except VidEditError as exc:
            raise _handle_error(exc) from exc

    @app.delete("/api/images/{image_id}")
    async def api_remove_image(image_id: str) -> dict[str, Any]:
        try:
            _, warnings, _, _ = session.mutate(
                None, lambda proj, _p, _w: remove_image_overlay(proj, image_id)
            )
            return await _notify_change(warnings)
        except VidEditError as exc:
            raise _handle_error(exc) from exc

    # --- Textos ---

    @app.post("/api/texts")
    async def api_add_text(body: AddTextPayload) -> dict[str, Any]:
        try:
            _, warnings, _, _ = session.mutate(
                None,
                lambda proj, _p, _w: add_text(
                    proj,
                    text=body.text,
                    start=body.start,
                    end=body.end,
                    position=body.position,
                    x=body.x,
                    y=body.y,
                    font=body.font,
                    size=body.size,
                    color=body.color,
                    outline_color=body.outline_color,
                    outline_width=body.outline_width,
                    bg_color=body.bg_color,
                    bold=body.bold,
                ),
            )
            return await _notify_change(warnings)
        except VidEditError as exc:
            raise _handle_error(exc) from exc

    @app.patch("/api/texts/{text_id}")
    async def api_update_text(text_id: str, body: UpdateTextPayload) -> dict[str, Any]:
        try:
            _, warnings, _, _ = session.mutate(
                None,
                lambda proj, _p, _w: update_text(
                    proj,
                    text_id,
                    text=body.text,
                    start=body.start,
                    end=body.end,
                    position=body.position,
                    x=body.x,
                    y=body.y,
                    font=body.font,
                    size=body.size,
                    color=body.color,
                    outline_color=body.outline_color,
                    outline_width=body.outline_width,
                    bg_color=body.bg_color,
                    clear_bg_color=body.clear_bg_color,
                    bold=body.bold,
                ),
            )
            return await _notify_change(warnings)
        except VidEditError as exc:
            raise _handle_error(exc) from exc

    @app.delete("/api/texts/{text_id}")
    async def api_remove_text(text_id: str) -> dict[str, Any]:
        try:
            _, warnings, _, _ = session.mutate(None, lambda proj, _p, _w: remove_text(proj, text_id))
            return await _notify_change(warnings)
        except VidEditError as exc:
            raise _handle_error(exc) from exc

    # --- Subtítulos ---

    @app.post("/api/subtitles")
    async def api_add_subtitle(body: AddSubtitlePayload) -> dict[str, Any]:
        try:
            _, warnings, _, _ = session.mutate(
                None, lambda proj, _p, _w: add_subtitle(proj, start=body.start, end=body.end, text=body.text)
            )
            return await _notify_change(warnings)
        except VidEditError as exc:
            raise _handle_error(exc) from exc

    @app.patch("/api/subtitles/style")
    async def api_set_subtitle_style(body: SubtitleStylePayload) -> dict[str, Any]:
        try:
            _, warnings, _, _ = session.mutate(
                None,
                lambda proj, _p, _w: set_subtitle_style(
                    proj,
                    style_preset=body.style_preset,
                    burn_in=body.burn_in,
                    font=body.font,
                    position=body.position,
                    x=body.x,
                    y=body.y,
                ),
            )
            return await _notify_change(warnings)
        except VidEditError as exc:
            raise _handle_error(exc) from exc

    @app.patch("/api/subtitles/{subtitle_id}")
    async def api_update_subtitle(subtitle_id: str, body: UpdateSubtitlePayload) -> dict[str, Any]:
        try:
            _, warnings, _, _ = session.mutate(
                None,
                lambda proj, _p, _w: update_subtitle(
                    proj, subtitle_id, start=body.start, end=body.end, text=body.text
                ),
            )
            return await _notify_change(warnings)
        except VidEditError as exc:
            raise _handle_error(exc) from exc

    @app.delete("/api/subtitles/{subtitle_id}")
    async def api_remove_subtitle(subtitle_id: str) -> dict[str, Any]:
        try:
            _, warnings, _, _ = session.mutate(None, lambda proj, _p, _w: remove_subtitle(proj, subtitle_id))
            return await _notify_change(warnings)
        except VidEditError as exc:
            raise _handle_error(exc) from exc

    @app.get("/api/subtitles/export.srt")
    def api_download_srt() -> Response:
        if session.project is None:
            raise HTTPException(status_code=404, detail="No hay ningún proyecto abierto.")
        if not session.project.subtitles.items:
            raise HTTPException(
                status_code=400, detail="El proyecto no contiene subtítulos para exportar."
            )
        srt_text = format_srt(session.project.subtitles.items)
        safe_name = (
            "".join(ch if ch.isalnum() or ch in ("-", "_") else "_" for ch in session.project.name).strip("_")
            or "subtitulos"
        )
        return Response(
            content=srt_text.encode("utf-8"),
            media_type="text/plain; charset=utf-8",
            headers={
                "Content-Disposition": f'attachment; filename="{safe_name}.srt"',
                "Access-Control-Allow-Origin": "*",
            },
        )

    @app.post("/api/subtitles/export")
    def api_export_srt_file(body: ExportSrtPayload) -> dict[str, Any]:
        if session.project is None:
            raise HTTPException(status_code=404, detail="No hay ningún proyecto abierto.")
        if not session.project.subtitles.items:
            raise HTTPException(
                status_code=400, detail="El proyecto no contiene subtítulos para exportar."
            )
        try:
            saved_path = export_srt(session.project, Path(body.output_path))
            return {
                "ok": True,
                "output_path": str(saved_path),
                "count": len(session.project.subtitles.items),
            }
        except VidEditError as exc:
            raise _handle_error(exc) from exc

    @app.post("/api/subtitles/import")
    async def api_import_srt(body: ImportSrtPayload) -> dict[str, Any]:
        if not body.file_path and body.content is None:
            raise HTTPException(
                status_code=400,
                detail="Debes proporcionar una ruta local (.srt) o el contenido del archivo de subtítulos.",
            )
        try:
            def _op(proj, _p, _w):
                if body.content is not None:
                    return import_srt_content(proj, body.content, append=body.append)
                return import_srt(proj, Path(body.file_path or ""), append=body.append)

            imported, warnings, _, _ = session.mutate(None, _op)
            payload = await _notify_change(warnings)
            payload["imported_count"] = len(imported)
            return payload
        except VidEditError as exc:
            raise _handle_error(exc) from exc

    # --- Importación manual de medios y selector nativo ---

    @app.post("/api/system/pick-file")
    async def api_pick_file(body: PickFilePayload) -> dict[str, Any]:
        try:
            chosen = await asyncio.to_thread(pick_local_file, body.kind)
            return {"ok": True, "cancelled": chosen is None, "path": chosen}
        except VidEditError as exc:
            raise _handle_error(exc) from exc

    @app.post("/api/media/import")
    async def api_import_media_by_path(body: ImportMediaPayload) -> dict[str, Any]:
        if not body.file_path.strip():
            raise HTTPException(status_code=400, detail="La ruta del archivo no puede estar vacía.")
        try:
            def _op(proj, proj_path, w):
                media_id, asset, created = import_media(proj, proj_path, Path(body.file_path.strip()))
                _add_media_to_target(
                    proj,
                    media_id=media_id,
                    asset=asset,
                    target=body.target,
                    start_at=body.start_at,
                    duration=body.duration,
                    volume=body.volume,
                    loop=body.loop,
                    warnings_out=w,
                )
                return media_id, created

            (media_id, created), warnings, _, _ = session.mutate(None, _op)
            payload = await _notify_change(warnings)
            payload["media_id"] = media_id
            payload["created"] = created
            return payload
        except VidEditError as exc:
            raise _handle_error(exc) from exc

    @app.post("/api/media/upload")
    async def api_upload_media(
        request: Request,
        filename: str,
        target: str = "library",
        start_at: float = 0.0,
        duration: float = 3.0,
        volume: float | None = None,
        loop: bool = False,
    ) -> dict[str, Any]:
        if session.project is None or session.project_path is None:
            raise HTTPException(status_code=404, detail="No hay ningún proyecto abierto.")
        dest_path = _allocate_upload_path(session.project_path, filename)
        total_bytes = 0
        try:
            with dest_path.open("wb") as handle:
                async for chunk in request.stream():
                    if chunk:
                        handle.write(chunk)
                        total_bytes += len(chunk)
            if total_bytes == 0:
                dest_path.unlink(missing_ok=True)
                raise HTTPException(status_code=400, detail="El archivo subido está vacío.")

            def _op(proj, proj_path, w):
                media_id, asset, created = import_media(proj, proj_path, dest_path)
                _add_media_to_target(
                    proj,
                    media_id=media_id,
                    asset=asset,
                    target=target,
                    start_at=start_at,
                    duration=duration,
                    volume=volume,
                    loop=loop,
                    warnings_out=w,
                )
                return media_id, created

            (media_id, created), warnings, _, _ = session.mutate(None, _op)
            payload = await _notify_change(warnings)
            payload["media_id"] = media_id
            payload["created"] = created
            return payload
        except HTTPException:
            dest_path.unlink(missing_ok=True)
            raise
        except VidEditError as exc:
            dest_path.unlink(missing_ok=True)
            raise _handle_error(exc) from exc
        except Exception as exc:
            dest_path.unlink(missing_ok=True)
            raise HTTPException(status_code=400, detail=f"Error al subir archivo: {exc}") from exc

    # --- Render ---

    @app.post("/api/render")
    def api_render(body: RenderPayload) -> dict[str, Any]:
        try:
            path, proj = session.resolve(None)
            job = jobs.submit(proj, path, Path(body.output_path), quality=body.quality)
            return {"ok": True, "job": job.to_dict()}
        except VidEditError as exc:
            raise _handle_error(exc) from exc

    @app.get("/api/render/{job_id}")
    def api_render_status(job_id: str) -> dict[str, Any]:
        try:
            return {"ok": True, "job": jobs.get(job_id).to_dict()}
        except VidEditError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc

    @app.get("/api/render/{job_id}/download")
    def api_render_download(job_id: str):
        try:
            job = jobs.get(job_id)
        except VidEditError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        if job.status != "completed":
            raise HTTPException(
                status_code=409,
                detail=f"El render '{job_id}' aún no ha finalizado (estado: {job.status}).",
            )
        out_path = Path(job.output_path)
        if not out_path.is_file():
            raise HTTPException(
                status_code=404, detail="El archivo MP4 renderizado no se encontró en disco."
            )
        return FileResponse(
            out_path,
            media_type="video/mp4",
            filename=out_path.name,
            headers={"Access-Control-Allow-Origin": "*"},
        )

    # --- WebSocket ---

    @app.websocket("/ws")
    async def websocket_endpoint(ws: WebSocket) -> None:
        await hub.connect(ws)
        try:
            while True:
                await ws.receive_text()
        except WebSocketDisconnect:
            hub.disconnect(ws)
        except Exception:
            hub.disconnect(ws)

    return app
