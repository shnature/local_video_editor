"""Pruebas unitarias de ASS, zonas seguras Reels, fuentes y compilador FFmpeg de Fase 2."""

from pathlib import Path

from videdit.core.editor import (
    add_audio_clip,
    add_clip,
    add_subtitle,
    add_text,
    create_project,
    set_subtitle_style,
    set_transition,
)
from videdit.media.ass_generator import (
    escape_ass_text,
    escape_ffmpeg_filter_path,
    generate_ass_content,
    hex_to_ass_color,
    project_needs_ass,
)
from videdit.media.compiler import build_render_command
from videdit.media.fonts import list_available_fonts
from videdit.models.presets import (
    MediaType,
    ProjectPreset,
    SubtitleStylePreset,
    TextPosition,
    TransitionType,
)
from videdit.models.project import MediaAsset


def test_ass_colors_text_and_windows_path_escaping() -> None:
    assert hex_to_ass_color("#FFFFFF") == "&H00FFFFFF"
    assert hex_to_ass_color("#FF0000") == "&H000000FF"  # RGB -> BGR
    assert hex_to_ass_color("#00000080") == "&H7F000000"  # alpha invertido
    assert escape_ass_text(r"A\B {hola}" + "\nLínea 2") == r"A\\B \{hola\}\NLínea 2"

    escaped = escape_ffmpeg_filter_path(Path(r"A:\Desarrollo de software\temp\sub.ass"))
    assert r"\:" in escaped
    assert "\\" not in escaped.replace(r"\:", "")


def test_ass_generation_respects_reels_safe_zones_and_segoe_ui(tmp_path: Path) -> None:
    proj = create_project(tmp_path / "p.json", preset=ProjectPreset.INSTAGRAM_REELS)
    assert project_needs_ass(proj) is False

    add_text(proj, "Título Reels", start=0.0, end=2.0, position=TextPosition.TOP_SAFE, bg_color="#000000AA")
    add_subtitle(proj, start=0.2, end=1.8, text="Subtítulo en español: ¡ñandú!")
    set_subtitle_style(proj, style_preset=SubtitleStylePreset.REELS_BOLD, burn_in=True)
    assert project_needs_ass(proj) is True

    ass = generate_ass_content(proj)
    assert "PlayResX: 1080" in ass
    assert "PlayResY: 1920" in ass
    assert "Style: Subtitle,Segoe UI," in ass
    assert "Style: Text_t1,Segoe UI," in ass
    assert "¡ñandú!" in ass

    # Verificar márgenes de zona segura en Style: Subtitle (MarginR >= 151px [14%], MarginV >= 422px [22%])
    sub_line = next(line for line in ass.splitlines() if line.startswith("Style: Subtitle,"))
    fields = sub_line.split(",")
    margin_r = int(fields[20])
    margin_v = int(fields[21])
    assert margin_r >= int(1080 * 0.14)
    assert margin_v >= int(1920 * 0.22)


def test_compiler_xfade_acrossfade_audio_mix_and_ass(tmp_path: Path) -> None:
    proj_dir = tmp_path / "mi proyecto fase 2"
    proj_dir.mkdir()
    proj_path = proj_dir / "project.json"
    proj = create_project(proj_path, preset=ProjectPreset.YOUTUBE_1080P)

    v1 = proj_dir / "v1.mp4"
    v2 = proj_dir / "v2.mp4"
    bgm = proj_dir / "bgm.mp3"
    ass_file = proj_dir / "subs.ass"
    for f in (v1, v2, bgm, ass_file):
        f.write_bytes(b"stub")

    proj.media["m1"] = MediaAsset(
        path="v1.mp4", type=MediaType.VIDEO, duration=3.0, width=1920, height=1080, fps=30.0, has_audio=True
    )
    proj.media["m2"] = MediaAsset(
        path="v2.mp4", type=MediaType.VIDEO, duration=3.0, width=1920, height=1080, fps=30.0, has_audio=True
    )
    proj.media["m3"] = MediaAsset(
        path="bgm.mp3", type=MediaType.AUDIO, duration=10.0, has_audio=True
    )

    c1 = add_clip(proj, "m1", fade_in=0.3)
    add_clip(proj, "m2", fade_out=0.3)
    set_transition(proj, c1.id, TransitionType.WIPE_LEFT, duration=0.5)
    add_audio_clip(proj, "m3", start_at=0.25, source_in=0.0, source_out=6.0, volume=0.15, fade_in=0.5, fade_out=0.5)

    cmd = build_render_command(
        proj,
        proj_path,
        proj_dir / "out.mp4",
        ffmpeg_bin=Path("ffmpeg"),
        ass_path=ass_file,
    )
    fc = cmd[cmd.index("-filter_complex") + 1]

    assert "settb=AVTB" in fc
    assert "xfade=transition=wipeleft:duration=0.500000:offset=2.500000" in fc
    assert "acrossfade=d=0.500000:c1=tri:c2=tri" in fc
    assert "fade=t=in:st=0:d=0.300000" in fc
    assert "adelay=250|250" in fc
    assert "amix=inputs=2:duration=first:dropout_transition=0:normalize=0,atrim=duration=5.500000[aout]" in fc
    assert "ass=filename=" in fc


def test_list_available_fonts_includes_segoe_ui(tmp_path: Path) -> None:
    info = list_available_fonts(tmp_path / "project.json")
    assert "Segoe UI" in info["default"]
    assert "Segoe UI" in info["system"]
