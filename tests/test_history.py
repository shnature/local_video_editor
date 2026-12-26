"""Pruebas unitarias de ProjectHistory y ProjectSession (undo/redo y rollback)."""

from pathlib import Path

import pytest

from videdit.core.editor import add_clip, set_project_preset
from videdit.core.history import ProjectHistory, ProjectSession
from videdit.core.storage import load_project
from videdit.exceptions import ProjectError, TimelineError
from videdit.models.presets import MediaType, ProjectPreset
from videdit.models.project import MediaAsset


def test_history_undo_redo_and_max_steps(tmp_path: Path) -> None:
    sess = ProjectSession(max_history=3)
    proj_path = tmp_path / "project.json"
    sess.create(proj_path, preset=ProjectPreset.YOUTUBE_1080P)

    with pytest.raises(ProjectError, match="deshacer"):
        sess.undo()
    with pytest.raises(ProjectError, match="rehacer"):
        sess.redo()

    # 4 mutaciones con límite 3 -> conserva las últimas 3
    for preset in (
        ProjectPreset.INSTAGRAM_REELS,
        ProjectPreset.YOUTUBE_1080P,
        ProjectPreset.INSTAGRAM_REELS,
        ProjectPreset.YOUTUBE_1080P,
    ):
        sess.mutate(None, lambda proj, _p, _w, pr=preset: set_project_preset(proj, pr))

    assert sess.history.undo_count == 3
    assert sess.project is not None
    assert sess.project.settings.preset == ProjectPreset.YOUTUBE_1080P

    # Undo restaura Reels y persiste en disco
    sess.undo()
    assert sess.project.settings.preset == ProjectPreset.INSTAGRAM_REELS
    assert load_project(proj_path).settings.preset == ProjectPreset.INSTAGRAM_REELS
    assert sess.history.can_redo is True

    # Redo vuelve a YouTube
    sess.redo()
    assert sess.project.settings.preset == ProjectPreset.YOUTUBE_1080P

    # Nueva mutación tras undo limpia redo_stack
    sess.undo()
    assert sess.history.can_redo is True
    sess.mutate(None, lambda proj, _p, _w: set_project_preset(proj, ProjectPreset.INSTAGRAM_REELS, fps=60))
    assert sess.history.can_redo is False


def test_session_rollback_on_failed_mutation_and_project_switch(tmp_path: Path) -> None:
    sess = ProjectSession()
    p1 = tmp_path / "p1.json"
    p2 = tmp_path / "p2.json"

    sess.create(p1, preset=ProjectPreset.YOUTUBE_1080P)
    assert sess.project is not None
    sess.project.media["m1"] = MediaAsset(
        path="v.mp4", type=MediaType.VIDEO, duration=4.0, width=1920, height=1080, fps=30.0, has_audio=True
    )

    with pytest.raises(TimelineError):
        sess.mutate(None, lambda proj, _p, _w: add_clip(proj, "m_inexistente"))
    assert sess.history.can_undo is False

    sess.mutate(None, lambda proj, _p, _w: add_clip(proj, "m1"))
    assert sess.history.can_undo is True

    # Abrir un segundo proyecto reinicia el historial
    sess.create(p2, preset=ProjectPreset.INSTAGRAM_REELS)
    assert sess.history.can_undo is False

    h = ProjectHistory(max_steps=2)
    assert h.undo_count == 0
