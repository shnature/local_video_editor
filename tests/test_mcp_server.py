"""Pruebas del servidor MCP (FastMCP), flujo completo, jobs en segundo plano y plugin Antigravity."""

import asyncio
import json
from pathlib import Path
import subprocess
import time

from videdit.media.binaries import find_binary
from videdit.media.probe import probe_media
from videdit.mcp_server.plugin_installer import find_repo_root, install_antigravity_plugin
from videdit.mcp_server.server import create_mcp_server


def _call(server, tool_name: str, args: dict) -> dict:
    result = asyncio.run(server.call_tool(tool_name, args))
    if getattr(result, "structuredContent", None) is not None:
        return result.structuredContent
    return json.loads(result.content[0].text)


def test_mcp_server_registers_all_expected_tools() -> None:
    server = create_mcp_server()
    tools = asyncio.run(server.list_tools())
    names = {t.name for t in tools}

    expected = {
        "create_project",
        "open_project",
        "get_project_summary",
        "set_project_preset",
        "undo",
        "redo",
        "list_fonts",
        "inspect_media",
        "import_media",
        "list_media",
        "add_clip",
        "trim_clip",
        "split_clip",
        "move_clip",
        "update_clip",
        "remove_clip",
        "set_transition",
        "remove_transition",
        "add_audio_clip",
        "update_audio_clip",
        "remove_audio_clip",
        "list_audio_clips",
        "add_text",
        "update_text",
        "remove_text",
        "list_texts",
        "import_srt",
        "export_srt",
        "set_subtitles",
        "add_subtitle",
        "update_subtitle",
        "remove_subtitle",
        "set_subtitle_style",
        "list_subtitles",
        "render_preview_frame",
        "render_video",
        "get_render_status",
    }
    assert expected.issubset(names)


def test_mcp_server_end_to_end_editing_undo_preview_and_render(tmp_path: Path) -> None:
    server = create_mcp_server()

    # Error controlado sin proyecto abierto
    no_proj = _call(server, "get_project_summary", {})
    assert no_proj["ok"] is False
    assert "proyecto" in no_proj["error"].lower()

    # Crear clip sintético real
    ffmpeg = str(find_binary("ffmpeg"))
    vid = tmp_path / "clip.mp4"
    subprocess.run(
        [
            ffmpeg, "-y",
            "-f", "lavfi", "-i", "color=c=#1e3a5f:s=640x360:d=2.0:r=30",
            "-f", "lavfi", "-i", "sine=frequency=440:duration=2.0",
            "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac",
            str(vid),
        ],
        check=True,
        capture_output=True,
    )

    proj_path = tmp_path / "project.json"
    res = _call(server, "create_project", {"project_path": str(proj_path), "preset": "instagram_reels"})
    assert res["ok"] is True
    assert res["summary"]["preset"] == "instagram_reels"

    imp = _call(server, "import_media", {"file_path": str(vid)})
    assert imp["ok"] is True and imp["media_id"] == "m1"

    c1 = _call(server, "add_clip", {"media_id": "m1", "source_in": 0.0, "source_out": 2.0})
    assert c1["ok"] is True

    spl = _call(server, "split_clip", {"clip_id": "c1", "at_seconds": 1.0})
    assert spl["ok"] is True and spl["summary"]["clip_count"] == 2

    tr = _call(server, "set_transition", {"clip_id": "c1", "transition_type": "crossfade", "duration": 0.3})
    assert tr["ok"] is True
    assert tr["summary"]["total_duration"] == 1.7

    # Undo quita la transición (vuelve a 2.0s) y Redo la restaura (1.7s)
    u = _call(server, "undo", {})
    assert u["ok"] is True and u["summary"]["total_duration"] == 2.0 and u["can_redo"] is True
    r = _call(server, "redo", {})
    assert r["ok"] is True and r["summary"]["total_duration"] == 1.7

    # Texto + subtítulos + preview frame
    tx = _call(server, "add_text", {"text": "MCP Test", "start": 0.0, "end": 1.7, "position": "top_safe"})
    assert tx["ok"] is True
    sb = _call(server, "add_subtitle", {"start": 0.1, "end": 1.5, "text": "Subtítulo desde MCP"})
    assert sb["ok"] is True
    st = _call(server, "set_subtitle_style", {"style_preset": "reels_bold", "burn_in": True})
    assert st["ok"] is True

    frame_out = tmp_path / "preview.png"
    prev = _call(server, "render_preview_frame", {"at_seconds": 0.8, "output_path": str(frame_out)})
    assert prev["ok"] is True and frame_out.is_file()

    # Render síncrono
    mp4_sync = tmp_path / "sync.mp4"
    ren = _call(server, "render_video", {"output_path": str(mp4_sync), "quality": "draft"})
    assert ren["ok"] is True and mp4_sync.is_file()
    probed = probe_media(mp4_sync)
    assert (probed.width, probed.height) == (1080, 1920)

    # Render en segundo plano + get_render_status
    mp4_bg = tmp_path / "bg.mp4"
    bg = _call(server, "render_video", {"output_path": str(mp4_bg), "quality": "draft", "background": True})
    assert bg["ok"] is True
    job_id = bg["job"]["job_id"]

    status = None
    for _ in range(60):
        st_res = _call(server, "get_render_status", {"job_id": job_id})
        assert st_res["ok"] is True
        status = st_res["job"]["status"]
        if status in ("completed", "failed"):
            break
        time.sleep(0.1)
    assert status == "completed"
    assert mp4_bg.is_file()

    # Job inexistente devuelve error controlado
    bad_job = _call(server, "get_render_status", {"job_id": "no-existe"})
    assert bad_job["ok"] is False


def test_antigravity_plugin_bundle_and_installer(tmp_path: Path) -> None:
    repo_root = find_repo_root()
    plugin_dir = repo_root / "antigravity-plugin"

    manifest = json.loads((plugin_dir / "plugin.json").read_text(encoding="utf-8"))
    assert manifest["name"] == "local-video-editor"
    assert (plugin_dir / manifest["logo"]).is_file()
    assert (plugin_dir / "skills" / "video-editor" / "SKILL.md").is_file()

    target = tmp_path / "plugins" / "local-video-editor"
    installed = install_antigravity_plugin(target_dir=target, repo_root=repo_root)
    # Segunda instalación idempotente
    installed2 = install_antigravity_plugin(target_dir=target, repo_root=repo_root)
    assert installed == installed2 == target.resolve()

    mcp_cfg = json.loads((installed / "mcp_config.json").read_text(encoding="utf-8"))
    videdit_srv = mcp_cfg["mcpServers"]["videdit"]
    assert "${REPO_ROOT}" not in json.dumps(videdit_srv)
    assert str(repo_root.resolve()) in videdit_srv["args"]
