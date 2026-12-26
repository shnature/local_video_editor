"""Pruebas unitarias de operaciones del editor y cálculos de timeline (RF-6 a RF-14)."""

from pathlib import Path

import pytest

from videdit.core.editor import (
    add_clip,
    create_project,
    get_project_summary,
    import_media,
    move_clip,
    remove_clip,
    split_clip,
    trim_clip,
    update_clip,
)
from videdit.exceptions import TimelineError
from videdit.models.presets import FitMode, MediaType, ProjectPreset
from videdit.models.project import MediaAsset


def _project_with_media(tmp_path: Path):
    project_path = tmp_path / "project.json"
    project = create_project(project_path, preset=ProjectPreset.YOUTUBE_1080P)
    project.media["m1"] = MediaAsset(
        path="v1.mp4", type=MediaType.VIDEO, duration=10.0, width=1920, height=1080, fps=30.0, has_audio=True
    )
    project.media["m2"] = MediaAsset(
        path="img.png", type=MediaType.IMAGE, duration=None, width=1080, height=1920, fps=None, has_audio=False
    )
    project.media["m3"] = MediaAsset(
        path="bgm.mp3", type=MediaType.AUDIO, duration=30.0, has_audio=True
    )
    return project, project_path


def test_import_media_deduplicates_by_resolved_path(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    project_path = tmp_path / "project.json"
    project = create_project(project_path)
    clip_file = tmp_path / "clips" / "a.mp4"
    clip_file.parent.mkdir()
    clip_file.write_bytes(b"fake")

    fake_asset = MediaAsset(
        path=str(clip_file), type=MediaType.VIDEO, duration=4.0, width=1280, height=720, fps=30.0, has_audio=True
    )
    monkeypatch.setattr("videdit.core.editor.probe_media", lambda p, ffprobe_bin=None: fake_asset.model_copy())

    m1, asset1, created1 = import_media(project, project_path, clip_file)
    m2, asset2, created2 = import_media(project, project_path, clip_file)

    assert created1 is True
    assert created2 is False
    assert m1 == m2 == "m1"
    assert asset1.path == "clips/a.mp4"
    assert asset2.path == "clips/a.mp4"


def test_clip_add_trim_split_move_update_remove_and_summary(tmp_path: Path) -> None:
    project, _ = _project_with_media(tmp_path)

    c1 = add_clip(project, "m1", source_in=1.0, source_out=7.0, fit_mode=FitMode.COVER)
    c2 = add_clip(project, "m2", duration=2.5, fit_mode=FitMode.BLUR_BG)
    assert c1.id == "c1"
    assert c2.id == "c2"

    # Trim c1 -> 2.0..6.0 (dur 4.0)
    trim_clip(project, "c1", source_in=2.0, source_out=6.0)
    assert c1.duration == 4.0

    # Split c1 at 1.5s -> c1 (2.0..3.5), c3 (3.5..6.0)
    first, second = split_clip(project, "c1", at_seconds=1.5)
    assert (first.source_in, first.source_out) == (2.0, 3.5)
    assert (second.source_in, second.source_out) == (3.5, 6.0)
    assert [c.id for c in project.video_track] == ["c1", "c3", "c2"]

    # Move c2 to index 0
    move_clip(project, "c2", 0)
    assert [c.id for c in project.video_track] == ["c2", "c1", "c3"]

    # Update c3
    update_clip(project, "c3", fit_mode=FitMode.FIT, volume=0.5, muted=True)
    assert project.video_track[2].fit_mode == FitMode.FIT
    assert project.video_track[2].volume == 0.5
    assert project.video_track[2].muted is True

    # Summary checks timeline positions
    summary = get_project_summary(project)
    assert summary["clip_count"] == 3
    assert summary["total_duration"] == pytest.approx(6.5)
    assert summary["clips"][0]["timeline_start"] == 0.0
    assert summary["clips"][0]["timeline_end"] == 2.5
    assert summary["clips"][1]["timeline_start"] == 2.5
    assert summary["clips"][1]["timeline_end"] == 4.0
    assert summary["clips"][2]["timeline_start"] == 4.0
    assert summary["clips"][2]["timeline_end"] == 6.5

    # Remove c1 does not remove m1 from media
    remove_clip(project, "c1")
    assert [c.id for c in project.video_track] == ["c2", "c3"]
    assert "m1" in project.media


def test_clip_validation_errors(tmp_path: Path) -> None:
    project, _ = _project_with_media(tmp_path)

    with pytest.raises(TimelineError):
        add_clip(project, "m_inexistente")
    with pytest.raises(TimelineError):
        add_clip(project, "m3")  # audio no permitido en video_track
    with pytest.raises(TimelineError):
        add_clip(project, "m1", source_in=-1.0, source_out=3.0)
    with pytest.raises(TimelineError):
        add_clip(project, "m1", source_in=5.0, source_out=5.0)
    with pytest.raises(TimelineError):
        add_clip(project, "m1", source_in=0.0, source_out=25.0)

    c1 = add_clip(project, "m1", source_in=0.0, source_out=4.0)
    with pytest.raises(TimelineError):
        split_clip(project, c1.id, at_seconds=0.0)
    with pytest.raises(TimelineError):
        split_clip(project, c1.id, at_seconds=4.0)
    with pytest.raises(TimelineError):
        move_clip(project, c1.id, 5)
    with pytest.raises(TimelineError):
        remove_clip(project, "c999")
