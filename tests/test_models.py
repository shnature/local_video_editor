"""Pruebas unitarias del modelo de proyecto, presets y persistencia (RF-1 a RF-4)."""

from pathlib import Path

import pytest

from videdit.core.editor import create_project, set_project_preset
from videdit.core.storage import format_media_path, load_project, resolve_media_path, save_project
from videdit.exceptions import ProjectError
from videdit.models.presets import MediaType, ProjectPreset
from videdit.models.project import MediaAsset


def test_create_youtube_and_reels_presets(tmp_path: Path) -> None:
    yt_path = tmp_path / "yt.json"
    yt = create_project(yt_path, preset=ProjectPreset.YOUTUBE_1080P, fps=60, name="Mi Video")
    assert yt.version == "1.0"
    assert yt.settings.width == 1920
    assert yt.settings.height == 1080
    assert yt.settings.fps == 60
    assert yt_path.is_file()

    reels_path = tmp_path / "reels.json"
    reels = create_project(reels_path, preset=ProjectPreset.INSTAGRAM_REELS)
    assert reels.settings.width == 1080
    assert reels.settings.height == 1920
    assert reels.settings.fps == 30

    reloaded = load_project(reels_path)
    assert reloaded == reels


def test_change_preset_preserves_media_and_clips(tmp_path: Path) -> None:
    project_path = tmp_path / "project.json"
    project = create_project(project_path, preset=ProjectPreset.YOUTUBE_1080P)
    project.media["m1"] = MediaAsset(
        path="clip.mp4",
        type=MediaType.VIDEO,
        duration=5.0,
        width=1920,
        height=1080,
        fps=30.0,
        has_audio=True,
        rotation=0,
    )
    set_project_preset(project, ProjectPreset.INSTAGRAM_REELS, fps=60)
    save_project(project, project_path)

    reloaded = load_project(project_path)
    assert reloaded.settings.preset == ProjectPreset.INSTAGRAM_REELS
    assert (reloaded.settings.width, reloaded.settings.height) == (1080, 1920)
    assert reloaded.settings.fps == 60
    assert "m1" in reloaded.media


def test_load_missing_or_corrupt_project_raises(tmp_path: Path) -> None:
    with pytest.raises(ProjectError):
        load_project(tmp_path / "no_existe.json")

    corrupt = tmp_path / "corrupt.json"
    corrupt.write_text("{json invalido", encoding="utf-8")
    with pytest.raises(ProjectError):
        load_project(corrupt)

    bad_schema = tmp_path / "bad.json"
    bad_schema.write_text('{"name": "x", "settings": {"fps": 999}}', encoding="utf-8")
    with pytest.raises(ProjectError):
        load_project(bad_schema)


def test_media_path_relative_inside_and_absolute_outside(tmp_path: Path) -> None:
    proj_dir = tmp_path / "mi proyecto"
    proj_dir.mkdir()
    project_path = proj_dir / "project.json"

    inside_file = proj_dir / "clips" / "intro.mp4"
    inside_file.parent.mkdir()
    inside_file.write_bytes(b"")

    outside_file = tmp_path / "externo" / "video.mp4"
    outside_file.parent.mkdir()
    outside_file.write_bytes(b"")

    rel = format_media_path(inside_file, project_path)
    assert rel == "clips/intro.mp4"
    assert resolve_media_path(rel, project_path) == inside_file.resolve()

    abs_stored = format_media_path(outside_file, project_path)
    assert Path(abs_stored).is_absolute()
    assert resolve_media_path(abs_stored, project_path) == outside_file.resolve()
