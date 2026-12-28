"""Pruebas de Spec 012: inicio autónomo de proyectos (create/open) y selector nativo .json."""

from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient

from videdit.core.history import ProjectSession
from videdit.server.app import create_web_app


def test_empty_session_exposes_default_projects_dir_and_creates_project(tmp_path: Path) -> None:
    session = ProjectSession()
    client = TestClient(create_web_app(session))

    r_empty = client.get("/api/project")
    assert r_empty.status_code == 200
    data_empty = r_empty.json()
    assert data_empty["has_project"] is False
    assert data_empty["default_projects_dir"]

    target_json = tmp_path / "nuevo_reel" / "project.json"
    r_create = client.post(
        "/api/project/create",
        json={
            "project_path": str(target_json),
            "preset": "instagram_reels",
            "name": "Mi Reel",
            "fps": 60,
        },
    )
    assert r_create.status_code == 200
    created = r_create.json()
    assert created["has_project"] is True
    assert created["project"]["name"] == "Mi Reel"
    assert created["project"]["settings"]["preset"] == "instagram_reels"
    assert created["project"]["settings"]["fps"] == 60
    assert target_json.is_file()


def test_open_project_switches_session_and_rejects_invalid(tmp_path: Path) -> None:
    session = ProjectSession()
    client = TestClient(create_web_app(session))

    p1 = tmp_path / "p1" / "project.json"
    p2 = tmp_path / "p2" / "project.json"
    assert client.post("/api/project/create", json={"project_path": str(p1), "name": "Primero"}).status_code == 200
    assert client.post("/api/project/create", json={"project_path": str(p2), "name": "Segundo"}).status_code == 200

    # Cambiar de vuelta al primero
    r_open = client.post("/api/project/open", json={"project_path": str(p1)})
    assert r_open.status_code == 200
    assert r_open.json()["project"]["name"] == "Primero"

    # Ruta inexistente -> 400
    assert client.post("/api/project/open", json={"project_path": str(tmp_path / "nope.json")}).status_code == 400

    # JSON corrupto -> 400
    corrupt = tmp_path / "corrupt.json"
    corrupt.write_text("{not valid json", encoding="utf-8")
    assert client.post("/api/project/open", json={"project_path": str(corrupt)}).status_code == 400


def test_pick_file_supports_project_and_project_save(tmp_path: Path) -> None:
    session = ProjectSession()
    client = TestClient(create_web_app(session))

    with patch("videdit.server.app.pick_local_file", return_value=str(tmp_path / "mi_proj.json")) as mock_pick:
        r_open = client.post("/api/system/pick-file", json={"kind": "project"})
        assert r_open.status_code == 200
        assert r_open.json()["cancelled"] is False
        mock_pick.assert_called_with("project")

        r_save = client.post("/api/system/pick-file", json={"kind": "project_save"})
        assert r_save.status_code == 200
        assert r_save.json()["cancelled"] is False
        mock_pick.assert_called_with("project_save")
