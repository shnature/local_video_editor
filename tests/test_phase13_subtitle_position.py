"""Pruebas de Spec 013: posición flexible de subtítulos (modelo, ASS, REST, MCP y frame preview)."""

import asyncio
from pathlib import Path
import subprocess

from fastapi.testclient import TestClient
import pytest

from videdit.core.editor import (
    add_clip,
    add_subtitle,
    create_project,
    import_media,
    set_subtitle_style,
)
from videdit.core.history import ProjectSession
from videdit.core.storage import load_project, save_project
from videdit.exceptions import TimelineError
from videdit.mcp_server.server import create_mcp_server
from videdit.media.ass_generator import generate_ass_content
from videdit.media.binaries import find_binary
from videdit.media.preview import render_preview_frame
from videdit.models.presets import ProjectPreset, SubtitleStylePreset, TextPosition
from videdit.models.project import Project
from videdit.server.app import create_web_app


def test_subtitles_config_backward_compatibility_and_validation() -> None:
    # Proyecto legacy sin position/x/y en subtitles carga con bottom_safe por defecto
    legacy = Project.model_validate(
        {
            "version": "1.0",
            "name": "legacy_proj",
            "subtitles": {
                "style_preset": "youtube_classic",
                "burn_in": True,
                "items": [{"id": "s1", "start": 0.0, "end": 1.5, "text": "Hola"}],
            },
        }
    )
    assert legacy.subtitles.position == TextPosition.BOTTOM_SAFE
    assert legacy.subtitles.x is None
    assert legacy.subtitles.y is None

    # Cambiar a presets y custom vía set_subtitle_style
    set_subtitle_style(legacy, position=TextPosition.CENTER)
    assert legacy.subtitles.position == TextPosition.CENTER
    assert legacy.subtitles.x is None

    # Pasar x e y promociona a custom automáticamente
    set_subtitle_style(legacy, x=0.45, y=0.68)
    assert legacy.subtitles.position == TextPosition.CUSTOM
    assert legacy.subtitles.x == 0.45
    assert legacy.subtitles.y == 0.68

    # Volver a top_safe limpia x e y
    set_subtitle_style(legacy, position=TextPosition.TOP_SAFE)
    assert legacy.subtitles.position == TextPosition.TOP_SAFE
    assert legacy.subtitles.x is None
    assert legacy.subtitles.y is None

    # Solo x sin y -> error claro
    with pytest.raises(TimelineError):
        set_subtitle_style(legacy, x=0.5)

    # custom sin coordenadas previas ni nuevas -> error claro
    with pytest.raises(TimelineError):
        set_subtitle_style(legacy, position=TextPosition.CUSTOM)


def test_ass_generation_for_all_subtitle_positions(tmp_path: Path) -> None:
    proj_path = tmp_path / "reels.json"
    proj = create_project(proj_path, preset=ProjectPreset.INSTAGRAM_REELS, name="reels_pos", fps=30)
    add_subtitle(proj, 0.2, 2.0, "Texto de prueba")
    set_subtitle_style(proj, style_preset=SubtitleStylePreset.REELS_BOLD)

    # top_safe -> Alignment=8
    set_subtitle_style(proj, position=TextPosition.TOP_SAFE)
    ass_top = generate_ass_content(proj)
    assert ",8,81,160," in ass_top

    # center -> Alignment=5
    set_subtitle_style(proj, position=TextPosition.CENTER)
    ass_center = generate_ass_content(proj)
    assert ",5,81,160,0,1" in ass_center

    # lower_third -> Alignment=2 con margen 28% de 1920 = 538
    set_subtitle_style(proj, position=TextPosition.LOWER_THIRD)
    ass_lower = generate_ass_content(proj)
    assert ",2,81,160,538,1" in ass_lower

    # custom -> Alignment=5 + {\pos(px,py)}
    set_subtitle_style(proj, position=TextPosition.CUSTOM, x=0.5, y=0.3)
    ass_custom = generate_ass_content(proj)
    assert r"{\pos(540,576)}Texto de prueba" in ass_custom


def test_rest_mcp_and_preview_frame_with_custom_subtitle_position(tmp_path: Path) -> None:
    ffmpeg = str(find_binary("ffmpeg"))
    video_path = tmp_path / "clip.mp4"
    subprocess.run(
        [
            ffmpeg,
            "-y",
            "-f",
            "lavfi",
            "-i",
            "color=c=0x1e293b:s=360x640:r=30:d=2.0",
            "-c:v",
            "libx264",
            "-pix_fmt",
            "yuv420p",
            str(video_path),
        ],
        check=True,
        capture_output=True,
    )

    proj_path = tmp_path / "proj.json"
    proj = create_project(proj_path, preset=ProjectPreset.INSTAGRAM_REELS, name="pos_test", fps=30)
    mid, _, _ = import_media(proj, proj_path, video_path)
    add_clip(proj, mid)
    add_subtitle(proj, 0.0, 2.0, "Subtítulo móvil")
    save_project(proj, proj_path)

    # REST PATCH /api/subtitles/style
    session = ProjectSession()
    session.open(proj_path)
    client = TestClient(create_web_app(session))

    r_ok = client.patch(
        "/api/subtitles/style",
        json={"style_preset": "reels_bold", "position": "custom", "x": 0.5, "y": 0.25},
    )
    assert r_ok.status_code == 200
    subs_cfg = r_ok.json()["project"]["subtitles"]
    assert subs_cfg["position"] == "custom"
    assert subs_cfg["x"] == 0.5
    assert subs_cfg["y"] == 0.25

    # REST error cuando falta y
    r_bad = client.patch("/api/subtitles/style", json={"position": "custom", "x": 0.4})
    assert r_bad.status_code == 400

    # MCP tool set_subtitle_style
    mcp = create_mcp_server(session)
    res = asyncio.run(
        mcp.call_tool(
            "set_subtitle_style",
            {"position": "top_safe", "project_path": str(proj_path)},
        )
    )
    sc = res.structured_content
    assert sc["ok"] is True
    assert sc["subtitles_config"]["position"] == "top_safe"
    assert sc["subtitles_config"]["x"] is None

    # Renderizar fotograma real de verificación en top_safe y en custom
    reloaded = load_project(proj_path)
    frame_top = render_preview_frame(reloaded, proj_path, at_seconds=0.8, output_path=tmp_path / "frame_top.png")
    assert frame_top.is_file() and frame_top.stat().st_size > 1000

    set_subtitle_style(reloaded, position=TextPosition.CUSTOM, x=0.5, y=0.35)
    frame_custom = render_preview_frame(reloaded, proj_path, at_seconds=0.8, output_path=tmp_path / "frame_custom.png")
    assert frame_custom.is_file() and frame_custom.stat().st_size > 1000
