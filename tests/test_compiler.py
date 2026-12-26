"""Pruebas unitarias del compilador de comandos FFmpeg (RF-15 a RF-18)."""

from pathlib import Path

import pytest

from videdit.core.editor import add_clip, create_project
from videdit.exceptions import RenderError
from videdit.media.compiler import build_render_command
from videdit.models.presets import FitMode, MediaType, ProjectPreset, RenderQuality
from videdit.models.project import MediaAsset


def test_compiler_builds_cover_fit_blur_and_audio_filters(tmp_path: Path) -> None:
    proj_dir = tmp_path / "carpeta con espacios"
    proj_dir.mkdir()
    project_path = proj_dir / "project.json"
    project = create_project(project_path, preset=ProjectPreset.INSTAGRAM_REELS, fps=30)

    f1 = proj_dir / "clip 1.mp4"
    f2 = proj_dir / "clip 2.mp4"
    f3 = proj_dir / "foto 3.png"
    for f in (f1, f2, f3):
        f.write_bytes(b"stub")

    project.media["m1"] = MediaAsset(
        path="clip 1.mp4", type=MediaType.VIDEO, duration=5.0, width=1920, height=1080, fps=30.0, has_audio=True
    )
    project.media["m2"] = MediaAsset(
        path="clip 2.mp4", type=MediaType.VIDEO, duration=5.0, width=1080, height=1920, fps=30.0, has_audio=False
    )
    project.media["m3"] = MediaAsset(
        path="foto 3.png", type=MediaType.IMAGE, duration=None, width=1920, height=1080, fps=None, has_audio=False
    )

    add_clip(project, "m1", source_in=1.0, source_out=3.0, fit_mode=FitMode.COVER, volume=0.8)
    add_clip(project, "m2", source_in=0.0, source_out=2.0, fit_mode=FitMode.FIT)
    add_clip(project, "m3", duration=1.5, fit_mode=FitMode.BLUR_BG)

    out_path = proj_dir / "salida final.mp4"
    cmd = build_render_command(
        project,
        project_path,
        out_path,
        quality=RenderQuality.DRAFT,
        ffmpeg_bin=Path("ffmpeg"),
    )

    fc_index = cmd.index("-filter_complex") + 1
    fc = cmd[fc_index]

    assert "scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920" in fc
    assert "scale=1080:1920:force_original_aspect_ratio=decrease,pad=1080:1920" in fc
    assert "gblur=sigma=25" in fc
    assert "volume=0.8000" in fc
    assert "anullsrc=r=48000:cl=stereo:d=2.000000[a1]" in fc
    assert "anullsrc=r=48000:cl=stereo:d=1.500000[a2]" in fc
    assert "concat=n=3:v=1:a=1[vbase][abase]" in fc
    assert "-preset" in cmd and "ultrafast" in cmd
    assert "-crf" in cmd and "28" in cmd


def test_compiler_rejects_empty_missing_and_overwrite_input(tmp_path: Path) -> None:
    project_path = tmp_path / "project.json"
    project = create_project(project_path)

    with pytest.raises(RenderError, match="vacío"):
        build_render_command(project, project_path, tmp_path / "out.mp4", ffmpeg_bin=Path("ffmpeg"))

    media_file = tmp_path / "in.mp4"
    project.media["m1"] = MediaAsset(
        path="in.mp4", type=MediaType.VIDEO, duration=3.0, width=1280, height=720, fps=30.0, has_audio=True
    )
    add_clip(project, "m1")

    with pytest.raises(RenderError, match="Falta el archivo"):
        build_render_command(project, project_path, tmp_path / "out.mp4", ffmpeg_bin=Path("ffmpeg"))

    media_file.write_bytes(b"stub")
    with pytest.raises(RenderError, match="coincidir con un archivo de entrada"):
        build_render_command(project, project_path, media_file, ffmpeg_bin=Path("ffmpeg"))
