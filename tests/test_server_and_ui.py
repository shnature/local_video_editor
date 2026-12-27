"""Pruebas de Fase 4: FastAPI REST, streaming Range, miniaturas, WebSocket y MCP App."""

import asyncio
import json
from pathlib import Path
import subprocess
import time

from fastapi.testclient import TestClient

from videdit.core.editor import add_audio_clip, add_clip, add_text, import_media
from videdit.core.history import ProjectSession
from videdit.core.storage import save_project
from videdit.mcp_server.server import create_mcp_server
from videdit.media.binaries import find_binary
from videdit.models.presets import ProjectPreset
from videdit.server.app import create_web_app, default_ui_html_path
from videdit.server.thumbnails import ThumbnailCache


def _create_sample_video(path: Path) -> Path:
    ffmpeg = str(find_binary("ffmpeg"))
    subprocess.run(
        [
            ffmpeg, "-y",
            "-f", "lavfi", "-i", "color=c=#1e3a5f:s=320x180:d=1.5:r=30",
            "-f", "lavfi", "-i", "sine=frequency=440:duration=1.5",
            "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac",
            str(path),
        ],
        check=True,
        capture_output=True,
    )
    return path


def test_web_server_rest_range_streaming_thumbnails_and_ws(tmp_path: Path) -> None:
    vid = _create_sample_video(tmp_path / "sample.mp4")
    proj_path = tmp_path / "project.json"
    sess = ProjectSession()
    sess.create(proj_path, preset=ProjectPreset.INSTAGRAM_REELS)
    assert sess.project is not None
    import_media(sess.project, proj_path, vid)
    add_clip(sess.project, "m1", source_in=0.0, source_out=1.5)
    save_project(sess.project, proj_path)

    app = create_web_app(sess, thumb_cache=ThumbnailCache(tmp_path / "thumbs"))
    with TestClient(app) as client:
        # HTML single-file compilado (contiene contención Grid y capas de escenario)
        html_resp = client.get("/")
        assert html_resp.status_code == 200
        assert "videdit" in html_resp.text
        assert "stage-bounds" in html_resp.text
        assert "media-error-banner" in html_resp.text
        assert "overlay-layer" in html_resp.text

        # GET /api/project
        proj_resp = client.get("/api/project")
        assert proj_resp.status_code == 200
        data = proj_resp.json()
        assert data["has_project"] is True
        assert data["summary"]["clip_count"] == 1

        # Streaming HTTP Range (200, 206, 416 y 404) + CORP cross-origin
        full_resp = client.get("/api/media/m1")
        assert full_resp.status_code == 200
        assert full_resp.headers["accept-ranges"] == "bytes"
        assert full_resp.headers["cross-origin-resource-policy"] == "cross-origin"
        total_len = len(full_resp.content)
        assert total_len > 100

        partial = client.get("/api/media/m1", headers={"Range": "bytes=0-99"})
        assert partial.status_code == 206
        assert len(partial.content) == 100
        assert partial.headers["content-range"] == f"bytes 0-99/{total_len}"

        bad_range = client.get("/api/media/m1", headers={"Range": "bytes=99999999-"})
        assert bad_range.status_code == 416

        not_found = client.get("/api/media/no_existe")
        assert not_found.status_code == 404

        # Miniatura JPEG cacheada + CORP cross-origin
        thumb = client.get("/api/thumbnails/m1")
        assert thumb.status_code == 200
        assert thumb.headers["content-type"].startswith("image/jpeg")
        assert thumb.headers["cross-origin-resource-policy"] == "cross-origin"
        assert len(thumb.content) > 500

        # CRUD REST + Undo/Redo
        t_resp = client.post(
            "/api/texts",
            json={"text": "Hola UI", "start": 0.0, "end": 1.2, "position": "top_safe"},
        )
        assert t_resp.status_code == 200
        assert t_resp.json()["summary"]["text_count"] == 1
        assert t_resp.json()["can_undo"] is True

        # Audio track: añadir, mutear/desmutear y streaming Range sobre el audio
        a_resp = client.post(
            "/api/audio",
            json={"media_id": "m1", "start_at": 0.2, "volume": 0.5, "fade_in": 0.1},
        )
        assert a_resp.status_code == 200
        assert a_resp.json()["summary"]["audio_clip_count"] == 1
        a_upd = client.patch("/api/audio/a1", json={"muted": True, "volume": 0.7})
        assert a_upd.status_code == 200
        assert a_upd.json()["project"]["audio_track"][0]["muted"] is True

        u_resp = client.post("/api/undo")
        assert u_resp.status_code == 200
        assert u_resp.json()["project"]["audio_track"][0]["muted"] is False

        r_resp = client.post("/api/redo")
        assert r_resp.status_code == 200
        assert r_resp.json()["project"]["audio_track"][0]["muted"] is True

        # WebSocket recibe notificación al editar desde disco (p. ej. Antigravity/CLI)
        with client.websocket_connect("/ws") as ws:
            time.sleep(0.1)
            add_text(sess.project, "Desde externo", start=0.2, end=1.0)
            save_project(sess.project, proj_path)
            msg = ws.receive_json()
            assert msg["type"] == "project_updated"


def test_mcp_app_resource_and_open_editor_ui_empty_and_loaded(tmp_path: Path) -> None:
    html_path = default_ui_html_path()
    assert html_path.is_file()
    assert html_path.stat().st_size < 2 * 1024 * 1024  # < 2 MiB

    server = create_mcp_server()
    resources = asyncio.run(server.list_resources())
    uris = {str(r.uri) for r in resources}
    assert "ui://videdit/editor.html" in uris

    # Lanzamiento con {} sin proyecto abierto (requisito de entrypoints MCP App)
    res_empty = asyncio.run(server.call_tool("open_editor_ui", {}))
    sc_empty = res_empty.structured_content
    assert sc_empty["ok"] is True
    assert sc_empty["has_project"] is False
    assert sc_empty["media_server_url"].startswith("http://127.0.0.1:")

    # Lanzamiento con proyecto real
    proj_path = tmp_path / "p.json"
    asyncio.run(server.call_tool("create_project", {"project_path": str(proj_path), "preset": "youtube_1080p"}))
    res_loaded = asyncio.run(server.call_tool("open_editor_ui", {}))
    sc_loaded = res_loaded.structured_content
    assert sc_loaded["ok"] is True
    assert sc_loaded["has_project"] is True
    assert sc_loaded["project"]["settings"]["preset"] == "youtube_1080p"

    # Herramienta app-only get_editor_state
    res_state = asyncio.run(server.call_tool("get_editor_state", {}))
    assert res_state.structured_content["has_project"] is True
