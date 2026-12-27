"""Pruebas de Spec 008: carril independiente de Música (con loop) e Imágenes superpuestas (image_track)."""

import asyncio
from pathlib import Path
import subprocess

from fastapi.testclient import TestClient
import pytest

from videdit.core.editor import (
    add_audio_clip,
    add_clip,
    add_image_overlay,
    add_subtitle,
    create_project,
    get_project_summary,
    import_media,
    remove_image_overlay,
    update_audio_clip,
    update_image_overlay,
)
from videdit.core.history import ProjectSession
from videdit.core.storage import load_project, save_project
from videdit.exceptions import TimelineError
from videdit.mcp_server.server import create_mcp_server
from videdit.media.binaries import find_binary
from videdit.media.compiler import build_render_command
from videdit.media.preview import render_preview_frame
from videdit.media.probe import probe_media
from videdit.media.renderer import render_project
from videdit.models.presets import AudioTrackKind, ImagePosition, ProjectPreset, RenderQuality
from videdit.server.app import create_web_app
from videdit.server.thumbnails import ThumbnailCache


def _create_video(path: Path, duration: float = 3.0) -> Path:
    ffmpeg = str(find_binary("ffmpeg"))
    subprocess.run(
        [
            ffmpeg, "-y",
            "-f", "lavfi", "-i", f"color=c=#1e3a5f:s=320x180:d={duration}:r=30",
            "-f", "lavfi", "-i", f"sine=frequency=440:duration={duration}",
            "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac",
            str(path),
        ],
        check=True,
        capture_output=True,
    )
    return path


def _create_short_audio(path: Path, duration: float = 1.0) -> Path:
    ffmpeg = str(find_binary("ffmpeg"))
    subprocess.run(
        [
            ffmpeg, "-y",
            "-f", "lavfi", "-i", f"sine=frequency=660:duration={duration}",
            "-c:a", "pcm_s16le",
            str(path),
        ],
        check=True,
        capture_output=True,
    )
    return path


def _create_rgba_png(path: Path) -> Path:
    ffmpeg = str(find_binary("ffmpeg"))
    subprocess.run(
        [
            ffmpeg, "-y",
            "-f", "lavfi", "-i", "color=c=0xFF4444@0.8:s=120x120:d=0.1,format=rgba",
            "-frames:v", "1",
            str(path),
        ],
        check=True,
        capture_output=True,
    )
    return path


def test_music_track_loop_image_overlay_crud_and_backward_compat(tmp_path: Path) -> None:
    vid = _create_video(tmp_path / "v.mp4", duration=3.0)
    music = _create_short_audio(tmp_path / "m.wav", duration=1.0)
    png = _create_rgba_png(tmp_path / "logo.png")
    proj_path = tmp_path / "project.json"

    proj = create_project(proj_path, preset=ProjectPreset.INSTAGRAM_REELS, name="Spec008")
    m_vid, _, _ = import_media(proj, proj_path, vid)
    m_mus, _, _ = import_media(proj, proj_path, music)
    m_img, _, _ = import_media(proj, proj_path, png)

    add_clip(proj, m_vid)
    a_voice = add_audio_clip(proj, m_mus, track=AudioTrackKind.AUDIO, volume=0.8)
    a_music = add_audio_clip(proj, m_mus, track=AudioTrackKind.MUSIC, loop=True, volume=0.15, fade_in=0.2, fade_out=0.3)
    assert a_voice.track == AudioTrackKind.AUDIO
    assert a_voice.loop is False
    assert a_music.track == AudioTrackKind.MUSIC
    assert a_music.loop is True

    updated_music = update_audio_clip(proj, a_music.id, loop=False, track=AudioTrackKind.AUDIO)
    assert updated_music.loop is False
    assert updated_music.track == AudioTrackKind.AUDIO
    update_audio_clip(proj, a_music.id, loop=True, track=AudioTrackKind.MUSIC)

    # ImageOverlay CRUD + validación
    with pytest.raises(TimelineError, match="solo admite imágenes"):
        add_image_overlay(proj, m_vid, start=0.0, end=1.0)

    ov = add_image_overlay(proj, m_img, start=0.2, end=2.5, position=ImagePosition.TOP_RIGHT, scale=0.3, opacity=0.85)
    assert ov.id == "img1"
    ov_upd = update_image_overlay(proj, ov.id, position=ImagePosition.CENTER, scale=0.4, opacity=0.9)
    assert ov_upd.position == ImagePosition.CENTER
    assert ov_upd.scale == 0.4

    summary = get_project_summary(proj)
    assert summary["music_clip_count"] == 1
    assert summary["image_overlay_count"] == 1

    # Persistencia y retrocompatibilidad
    save_project(proj, proj_path)
    reloaded = load_project(proj_path)
    assert len(reloaded.image_track) == 1
    assert reloaded.audio_track[1].track == AudioTrackKind.MUSIC
    assert reloaded.audio_track[1].loop is True

    removed = remove_image_overlay(reloaded, ov.id)
    assert removed.id == "img1"
    assert len(reloaded.image_track) == 0


def test_ffmpeg_render_and_preview_with_loop_music_and_image_overlay(tmp_path: Path) -> None:
    vid = _create_video(tmp_path / "base.mp4", duration=2.5)
    music = _create_short_audio(tmp_path / "loop.wav", duration=0.8)
    png = _create_rgba_png(tmp_path / "badge.png")
    proj_path = tmp_path / "project.json"

    proj = create_project(proj_path, preset=ProjectPreset.INSTAGRAM_REELS, name="Render008")
    m_vid, _, _ = import_media(proj, proj_path, vid)
    m_mus, _, _ = import_media(proj, proj_path, music)
    m_img, _, _ = import_media(proj, proj_path, png)

    add_clip(proj, m_vid)
    add_audio_clip(proj, m_mus, track=AudioTrackKind.MUSIC, loop=True, volume=0.2, fade_in=0.2, fade_out=0.2)
    add_image_overlay(proj, m_img, start=0.0, end=2.5, position=ImagePosition.TOP_LEFT, scale=0.35, opacity=0.9)
    add_subtitle(proj, start=0.0, end=2.5, text="Subtítulo sobre imagen")
    save_project(proj, proj_path)

    out_mp4 = tmp_path / "out.mp4"
    cmd = build_render_command(proj, proj_path, out_mp4, quality=RenderQuality.DRAFT)
    fc = cmd[cmd.index("-filter_complex") + 1]
    assert "aloop=loop=-1" in fc
    assert "overlay=" in fc
    assert "colorchannelmixer=aa=0.9000" in fc

    res = render_project(proj, proj_path, out_mp4, quality=RenderQuality.DRAFT)
    assert res.output_path.is_file()
    probed = probe_media(res.output_path)
    assert probed.width == 1080
    assert probed.height == 1920
    assert probed.has_audio is True
    assert probed.duration is not None and abs(probed.duration - 2.5) < 0.3

    frame = render_preview_frame(proj, proj_path, at_seconds=1.0, output_path=tmp_path / "preview.png")
    assert frame.is_file()
    assert frame.stat().st_size > 1000


def test_mcp_and_rest_support_music_track_image_overlays_and_webp_mime(tmp_path: Path) -> None:
    vid = _create_video(tmp_path / "v.mp4", duration=2.0)
    music = _create_short_audio(tmp_path / "m.wav", duration=1.0)
    png = _create_rgba_png(tmp_path / "sticker.png")
    webp_fake = tmp_path / "sample.webp"
    webp_fake.write_bytes(b"RIFF\x00\x00\x00\x00WEBP")
    proj_path = tmp_path / "p.json"

    # MCP tools
    server = create_mcp_server()
    tools = {t.name for t in asyncio.run(server.list_tools())}
    assert {"add_image_overlay", "update_image_overlay", "remove_image_overlay", "list_image_overlays"} <= tools

    asyncio.run(server.call_tool("create_project", {"project_path": str(proj_path), "preset": "youtube_1080p"}))
    asyncio.run(server.call_tool("import_media", {"file_path": str(vid)}))
    asyncio.run(server.call_tool("import_media", {"file_path": str(music)}))
    asyncio.run(server.call_tool("import_media", {"file_path": str(png)}))
    asyncio.run(server.call_tool("add_clip", {"media_id": "m1"}))

    res_m = asyncio.run(
        server.call_tool("add_audio_clip", {"media_id": "m2", "track": "music", "loop": True, "volume": 0.15})
    )
    assert res_m.structured_content["ok"] is True
    assert res_m.structured_content["audio_clip"]["track"] == "music"
    assert res_m.structured_content["audio_clip"]["loop"] is True

    res_img = asyncio.run(
        server.call_tool("add_image_overlay", {"media_id": "m3", "start": 0.0, "end": 1.5, "position": "top_right"})
    )
    assert res_img.structured_content["ok"] is True
    assert res_img.structured_content["image_overlay"]["id"] == "img1"

    # REST + MIME .webp
    sess = ProjectSession()
    sess.open(proj_path)
    assert sess.project is not None
    # Añadimos media .webp manualmente al inventario para comprobar cabecera MIME en /api/media
    from videdit.models.presets import MediaType
    from videdit.models.project import MediaAsset

    sess.project.media["m_webp"] = MediaAsset(path=str(webp_fake), type=MediaType.IMAGE, width=10, height=10)
    app = create_web_app(sess, thumb_cache=ThumbnailCache(tmp_path / "thumbs"))
    with TestClient(app) as client:
        webp_resp = client.get("/api/media/m_webp")
        assert webp_resp.status_code == 200
        assert webp_resp.headers["content-type"].startswith("image/webp")

        upd_img = client.patch("/api/images/img1", json={"scale": 0.5, "opacity": 0.75})
        assert upd_img.status_code == 200
        assert upd_img.json()["project"]["image_track"][0]["scale"] == 0.5

        del_img = client.delete("/api/images/img1")
        assert del_img.status_code == 200
        assert del_img.json()["summary"]["image_overlay_count"] == 0
