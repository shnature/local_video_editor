"""Pruebas de Spec 011: importación manual de medios, subida sin multipart, SRT y selector nativo."""

from pathlib import Path
import subprocess
from unittest.mock import patch

from fastapi.testclient import TestClient

from videdit.core.editor import create_project
from videdit.core.history import ProjectSession
from videdit.media.binaries import find_binary
from videdit.models.presets import ProjectPreset
from videdit.server.app import create_web_app


def _generate_assets(tmp_path: Path) -> tuple[Path, Path, Path, Path]:
    ffmpeg = str(find_binary("ffmpeg"))
    video_path = tmp_path / "sample.mp4"
    audio_path = tmp_path / "song.wav"
    image_path = tmp_path / "logo.png"
    srt_path = tmp_path / "subs.srt"

    subprocess.run(
        [
            ffmpeg,
            "-y",
            "-f",
            "lavfi",
            "-i",
            "color=c=0x0f172a:s=320x180:r=30:d=2.0",
            "-c:v",
            "libx264",
            "-pix_fmt",
            "yuv420p",
            str(video_path),
        ],
        check=True,
        capture_output=True,
    )
    subprocess.run(
        [
            ffmpeg,
            "-y",
            "-f",
            "lavfi",
            "-i",
            "sine=frequency=330:sample_rate=44100:duration=2.5",
            "-c:a",
            "pcm_s16le",
            str(audio_path),
        ],
        check=True,
        capture_output=True,
    )
    subprocess.run(
        [
            ffmpeg,
            "-y",
            "-f",
            "lavfi",
            "-i",
            "color=c=0x38bdf8:s=128x128:d=1",
            "-frames:v",
            "1",
            str(image_path),
        ],
        check=True,
        capture_output=True,
    )
    srt_path.write_text(
        "1\n00:00:00,100 --> 00:00:01,200\nPrimer subtítulo\n\n"
        "2\n00:00:01,300 --> 00:00:02,000\nSegundo subtítulo\n",
        encoding="utf-8",
    )
    return video_path, audio_path, image_path, srt_path


def _new_client(tmp_path: Path) -> TestClient:
    proj_path = tmp_path / "proj.json"
    create_project(project_path=proj_path, name="manual_import", preset=ProjectPreset.YOUTUBE_1080P, fps=30)
    session = ProjectSession()
    session.open(proj_path)
    return TestClient(create_web_app(session))


def test_import_media_by_path_for_all_targets_and_dedup(tmp_path: Path) -> None:
    video_path, audio_path, image_path, _ = _generate_assets(tmp_path)
    client = _new_client(tmp_path)

    # Video -> video_track
    r_vid = client.post("/api/media/import", json={"file_path": str(video_path), "target": "video"})
    assert r_vid.status_code == 200
    d_vid = r_vid.json()
    assert d_vid["created"] is True
    assert len(d_vid["project"]["video_track"]) == 1

    # Re-importar misma ruta reutiliza media_id
    r_vid2 = client.post("/api/media/import", json={"file_path": str(video_path), "target": "video"})
    assert r_vid2.status_code == 200
    assert r_vid2.json()["created"] is False
    assert r_vid2.json()["media_id"] == d_vid["media_id"]
    assert len(r_vid2.json()["project"]["video_track"]) == 2

    # Audio -> music track con loop
    r_mus = client.post(
        "/api/media/import",
        json={"file_path": str(audio_path), "target": "music", "start_at": 0.5, "volume": 0.25, "loop": True},
    )
    assert r_mus.status_code == 200
    ac = r_mus.json()["project"]["audio_track"][0]
    assert ac["track"] == "music"
    assert ac["loop"] is True
    assert ac["volume"] == 0.25
    assert ac["start_at"] == 0.5

    # Imagen -> image_track (superpuesta) y luego -> video_track (clip)
    r_img = client.post(
        "/api/media/import",
        json={"file_path": str(image_path), "target": "image", "start_at": 0.2, "duration": 2.5},
    )
    assert r_img.status_code == 200
    assert len(r_img.json()["project"]["image_track"]) == 1

    r_img_vid = client.post(
        "/api/media/import",
        json={"file_path": str(image_path), "target": "video", "duration": 4.0},
    )
    assert r_img_vid.status_code == 200
    assert len(r_img_vid.json()["project"]["video_track"]) == 3

    # Incompatibilidad de tipo -> 400
    r_bad = client.post("/api/media/import", json={"file_path": str(audio_path), "target": "video"})
    assert r_bad.status_code == 400


def test_upload_media_binary_deduplicates_filenames_and_cleans_invalid(tmp_path: Path) -> None:
    _, _, image_path, _ = _generate_assets(tmp_path)
    client = _new_client(tmp_path)
    raw_bytes = image_path.read_bytes()

    r1 = client.post(
        "/api/media/upload?filename=logo.png&target=image&start_at=0&duration=2",
        content=raw_bytes,
        headers={"Content-Type": "application/octet-stream"},
    )
    assert r1.status_code == 200
    assert (tmp_path / "imported_media" / "logo.png").is_file()

    # Segunda subida con el mismo nombre genera logo_1.png sin sobrescribir
    r2 = client.post(
        "/api/media/upload?filename=logo.png&target=library",
        content=raw_bytes,
        headers={"Content-Type": "application/octet-stream"},
    )
    assert r2.status_code == 200
    assert (tmp_path / "imported_media" / "logo_1.png").is_file()

    # Archivo inválido -> 400 y se elimina el archivo temporal de imported_media/
    r_bad = client.post(
        "/api/media/upload?filename=corrupto.mp4&target=video",
        content=b"not a real mp4 file",
        headers={"Content-Type": "application/octet-stream"},
    )
    assert r_bad.status_code == 400
    assert not (tmp_path / "imported_media" / "corrupto.mp4").exists()


def test_import_srt_by_path_and_content_replace_and_append(tmp_path: Path) -> None:
    _, _, _, srt_path = _generate_assets(tmp_path)
    client = _new_client(tmp_path)

    r1 = client.post("/api/subtitles/import", json={"file_path": str(srt_path), "append": False})
    assert r1.status_code == 200
    assert r1.json()["imported_count"] == 2
    assert len(r1.json()["project"]["subtitles"]["items"]) == 2

    extra_srt = "1\n00:00:02,500 --> 00:00:03,500\nTercer subtítulo\n"
    r2 = client.post("/api/subtitles/import", json={"content": extra_srt, "append": True})
    assert r2.status_code == 200
    assert r2.json()["imported_count"] == 1
    assert len(r2.json()["project"]["subtitles"]["items"]) == 3

    # SRT inválido -> 400
    r_bad = client.post("/api/subtitles/import", json={"content": "esto no es un srt válido", "append": False})
    assert r_bad.status_code == 400


def test_pick_file_endpoint_success_and_cancelled(tmp_path: Path) -> None:
    client = _new_client(tmp_path)

    with patch("videdit.server.app.pick_local_file", return_value="C:\\Videos\\demo.mp4"):
        r_ok = client.post("/api/system/pick-file", json={"kind": "video"})
        assert r_ok.status_code == 200
        assert r_ok.json() == {"ok": True, "cancelled": False, "path": "C:\\Videos\\demo.mp4"}

    with patch("videdit.server.app.pick_local_file", return_value=None):
        r_cancel = client.post("/api/system/pick-file", json={"kind": "video"})
        assert r_cancel.status_code == 200
        assert r_cancel.json() == {"ok": True, "cancelled": True, "path": None}
