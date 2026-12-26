"""Pruebas de Fase 5: silencios (FFmpeg), auto-subtítulos locales, plantillas de estilo y MCP/CLI."""

import asyncio
from pathlib import Path
import subprocess

import pytest

from videdit.cli import main
from videdit.core.editor import (
    add_clip,
    add_text,
    create_project,
    import_media,
    remove_clip_silences,
    set_subtitle_style,
    set_transition,
)
from videdit.core.templates import (
    apply_style_template,
    delete_style_template,
    list_style_templates,
    save_style_template,
)
from videdit.exceptions import ProjectError, TimelineError
from videdit.mcp_server.server import create_mcp_server
from videdit.media.binaries import find_binary
from videdit.media.probe import probe_media
from videdit.media.renderer import render_project
from videdit.media.silence import detect_silences
from videdit.media.transcribe import (
    TranscriptSegment,
    generate_auto_subtitles,
    wrap_and_split_segments,
)
from videdit.models.presets import (
    ProjectPreset,
    RenderQuality,
    SubtitleStylePreset,
    TextPosition,
    TransitionType,
)


def _create_video_with_middle_silence(path: Path) -> Path:
    """Genera un video de 4.0s: 1.2s tono + 1.6s silencio + 1.2s tono."""
    ffmpeg = str(find_binary("ffmpeg"))
    subprocess.run(
        [
            ffmpeg, "-y",
            "-f", "lavfi", "-i", "color=c=#1e3a5f:s=320x180:d=4.0:r=30",
            "-f", "lavfi", "-i", "sine=frequency=440:duration=1.2",
            "-f", "lavfi", "-i", "anullsrc=r=48000:cl=stereo:d=1.6",
            "-f", "lavfi", "-i", "sine=frequency=660:duration=1.2",
            "-filter_complex", "[1:a][2:a][3:a]concat=n=3:v=0:a=1[aout]",
            "-map", "0:v", "-map", "[aout]",
            "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac",
            str(path),
        ],
        check=True,
        capture_output=True,
    )
    return path


def test_detect_and_remove_clip_silences_real_ffmpeg(tmp_path: Path) -> None:
    vid = _create_video_with_middle_silence(tmp_path / "hablado.mp4")

    report = detect_silences(vid, noise_db=-35.0, min_duration=0.6)
    assert len(report.silences) == 1
    assert report.silences[0].duration == pytest.approx(1.6, abs=0.25)
    assert len(report.speech_segments) == 2

    proj_path = tmp_path / "project.json"
    proj = create_project(proj_path, preset=ProjectPreset.YOUTUBE_1080P)
    mid, _, _ = import_media(proj, proj_path, vid)
    c1 = add_clip(proj, mid)

    clips, silences_cut = remove_clip_silences(
        proj, proj_path, c1.id, noise_db=-35.0, min_duration=0.6, padding=0.1
    )
    assert silences_cut == 1
    assert len(clips) == 2

    out_mp4 = tmp_path / "sin_silencios.mp4"
    render_project(proj, proj_path, out_mp4, quality=RenderQuality.DRAFT)
    probed = probe_media(out_mp4)
    # 1.2 + 1.2 + 0.2 padding ≈ 2.6s (claramente menor que los 4.0s originales)
    assert probed.duration is not None
    assert 2.2 <= probed.duration <= 3.1


def test_wrap_and_split_and_auto_subtitles_mock_and_real_import(tmp_path: Path) -> None:
    # Verifica que faster-whisper está realmente instalado en .venv
    import faster_whisper  # noqa: F401

    long_seg = [
        TranscriptSegment(
            start=0.0,
            end=4.0,
            text="Este es un texto bastante largo que debe dividirse en bloques legibles para Instagram Reels",
        )
    ]
    reels_blocks = wrap_and_split_segments(long_seg, max_chars_per_line=22, max_lines=2)
    assert len(reels_blocks) >= 2
    for b in reels_blocks:
        lines = b.text.split("\n")
        assert len(lines) <= 2
        assert all(len(line) <= 22 for line in lines)

    vid = _create_video_with_middle_silence(tmp_path / "clip.mp4")
    proj_path = tmp_path / "project.json"
    proj = create_project(proj_path, preset=ProjectPreset.INSTAGRAM_REELS)
    mid, _, _ = import_media(proj, proj_path, vid)
    add_clip(proj, mid, source_in=0.0, source_out=2.0)

    def _fake_transcriber(wav_path: Path, model: str, lang: str | None):
        assert wav_path.is_file() and wav_path.stat().st_size > 1000
        return [TranscriptSegment(start=0.1, end=1.8, text="Hola desde auto subtítulos locales")], "es"

    items, detected_lang = generate_auto_subtitles(
        proj, proj_path, transcriber=_fake_transcriber
    )
    assert detected_lang == "es"
    assert len(items) == 1
    assert len(proj.subtitles.items) == 1


def test_style_templates_crud_and_apply(tmp_path: Path) -> None:
    tpl_file = tmp_path / "templates.json"
    p1 = create_project(tmp_path / "p1.json", preset=ProjectPreset.INSTAGRAM_REELS, fps=60)
    set_subtitle_style(p1, style_preset=SubtitleStylePreset.REELS_BOLD, burn_in=True, font="Segoe UI")
    add_text(p1, "Título", start=0.0, end=2.0, position=TextPosition.TOP_SAFE, color="#FFEE00", bg_color="#000000CC")

    saved = save_style_template(p1, name="mi-reel-pro", description="Estilo amarillo", templates_path=tpl_file)
    assert saved.name == "mi-reel-pro"
    assert len(list_style_templates(tpl_file)) == 1

    # Aplicar a un proyecto nuevo de YouTube
    p2 = create_project(tmp_path / "p2.json", preset=ProjectPreset.YOUTUBE_1080P, fps=30)
    add_text(p2, "Otro título", start=0.0, end=2.0)
    apply_style_template(p2, name="mi-reel-pro", apply_preset=True, apply_to_existing_texts=True, templates_path=tpl_file)

    assert p2.settings.preset == ProjectPreset.INSTAGRAM_REELS
    assert p2.settings.fps == 60
    assert p2.subtitles.style_preset == SubtitleStylePreset.REELS_BOLD
    assert p2.text_track[0].style.color == "#FFEE00"

    delete_style_template("mi-reel-pro", templates_path=tpl_file)
    assert list_style_templates(tpl_file) == []

    with pytest.raises(ProjectError):
        apply_style_template(p2, name="no-existe", templates_path=tpl_file)


def test_mcp_registers_phase5_tools_and_cli_silence_detect(tmp_path: Path) -> None:
    server = create_mcp_server()
    tools = {t.name for t in asyncio.run(server.list_tools())}
    expected_p5 = {
        "detect_silences",
        "remove_clip_silences",
        "auto_subtitles",
        "save_style_template",
        "list_style_templates",
        "apply_style_template",
        "delete_style_template",
    }
    assert expected_p5.issubset(tools)

    vid = _create_video_with_middle_silence(tmp_path / "cli_sil.mp4")
    assert main(["silence", "detect", str(vid)]) == 0
    assert main(["template", "list"]) == 0
