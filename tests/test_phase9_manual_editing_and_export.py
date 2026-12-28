"""Pruebas de Spec 009: edición manual (trim video/audio/subtítulos) y exportación/descarga MP4 + SRT."""

from pathlib import Path
import time

from fastapi.testclient import TestClient

from videdit.core.editor import (
    add_audio_clip,
    add_clip,
    add_subtitle,
    create_project,
    import_media,
)
from videdit.core.history import ProjectSession
from videdit.core.storage import save_project
from videdit.mcp_server.jobs import RenderJob, RenderJobManager
from videdit.media.binaries import find_binary
from videdit.models.presets import AudioTrackKind, ProjectPreset
from videdit.server.app import create_web_app

import subprocess


def _make_media(tmp_path: Path) -> tuple[Path, Path]:
    ffmpeg = str(find_binary("ffmpeg"))
    video_path = tmp_path / "clip.mp4"
    audio_path = tmp_path / "music.wav"

    subprocess.run(
        [
            ffmpeg,
            "-y",
            "-f",
            "lavfi",
            "-i",
            "color=c=0x1e293b:s=320x180:r=24:d=3.0",
            "-f",
            "lavfi",
            "-i",
            "sine=frequency=440:sample_rate=44100:duration=3.0",
            "-c:v",
            "libx264",
            "-pix_fmt",
            "yuv420p",
            "-c:a",
            "aac",
            "-shortest",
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
            "sine=frequency=220:sample_rate=44100:duration=4.0",
            "-c:a",
            "pcm_s16le",
            str(audio_path),
        ],
        check=True,
        capture_output=True,
    )
    return video_path, audio_path


def _build_session(tmp_path: Path) -> tuple[ProjectSession, Path]:
    video_path, audio_path = _make_media(tmp_path)
    proj_path = tmp_path / "proyecto_manual.json"
    proj = create_project(
        project_path=proj_path,
        name="demo_manual",
        preset=ProjectPreset.YOUTUBE_1080P,
        fps=30,
    )
    save_project(proj, proj_path)

    m_vid, _, _ = import_media(proj, proj_path, video_path)
    m_aud, _, _ = import_media(proj, proj_path, audio_path)
    add_clip(proj, m_vid, source_in=0.0, source_out=3.0)
    add_audio_clip(proj, m_aud, track=AudioTrackKind.MUSIC, start_at=0.0, source_in=0.0, source_out=3.0, volume=0.3)
    add_subtitle(proj, start=0.2, end=1.5, text="Hola mundo")
    save_project(proj, proj_path)

    session = ProjectSession()
    session.open(proj_path)
    return session, proj_path


def test_manual_trim_video_audio_and_subtitles_via_rest(tmp_path: Path) -> None:
    session, _ = _build_session(tmp_path)
    app = create_web_app(session)
    client = TestClient(app)

    # Recortar video clip (source_in / source_out)
    r_clip = client.patch("/api/clips/c1", json={"source_in": 0.5, "source_out": 2.5})
    assert r_clip.status_code == 200
    clip = r_clip.json()["project"]["video_track"][0]
    assert clip["source_in"] == 0.5
    assert clip["source_out"] == 2.5

    # Recortar y desplazar clip de música
    r_aud = client.patch("/api/audio/a1", json={"start_at": 0.4, "source_in": 0.5, "source_out": 3.5})
    assert r_aud.status_code == 200
    aud = r_aud.json()["project"]["audio_track"][0]
    assert aud["start_at"] == 0.4
    assert aud["source_in"] == 0.5
    assert aud["source_out"] == 3.5

    # Editar subtítulo y estilo global (incluyendo fuente)
    r_sub = client.patch("/api/subtitles/s1", json={"start": 0.3, "end": 1.8, "text": "Texto editado"})
    assert r_sub.status_code == 200
    sub = r_sub.json()["project"]["subtitles"]["items"][0]
    assert sub["text"] == "Texto editado"
    assert sub["end"] == 1.8

    r_style = client.patch(
        "/api/subtitles/style",
        json={"style_preset": "reels_bold", "burn_in": True, "font": "Arial"},
    )
    assert r_style.status_code == 200
    assert r_style.json()["project"]["subtitles"]["font"] == "Arial"
    assert r_style.json()["project"]["subtitles"]["style_preset"] == "reels_bold"


def test_srt_download_and_file_export_endpoints(tmp_path: Path) -> None:
    session, _ = _build_session(tmp_path)
    app = create_web_app(session)
    client = TestClient(app)

    # Descarga directa GET /api/subtitles/export.srt
    resp = client.get("/api/subtitles/export.srt")
    assert resp.status_code == 200
    assert "text/plain" in resp.headers["content-type"]
    assert 'filename="demo_manual.srt"' in resp.headers["content-disposition"]
    assert "Hola mundo" in resp.text
    assert "00:00:00,200 --> 00:00:01,500" in resp.text

    # Guardado en disco POST /api/subtitles/export
    out_srt = tmp_path / "exports" / "final.srt"
    resp_save = client.post("/api/subtitles/export", json={"output_path": str(out_srt)})
    assert resp_save.status_code == 200
    data = resp_save.json()
    assert data["ok"] is True
    assert data["count"] == 1
    assert out_srt.is_file()
    assert "Hola mundo" in out_srt.read_text(encoding="utf-8")

    # Si eliminamos los subtítulos, exportar devuelve 400
    client.delete("/api/subtitles/s1")
    resp_empty = client.get("/api/subtitles/export.srt")
    assert resp_empty.status_code == 400


def test_render_download_endpoint_states_and_completed_mp4(tmp_path: Path) -> None:
    session, _ = _build_session(tmp_path)
    jobs = RenderJobManager()
    app = create_web_app(session, job_manager=jobs)
    client = TestClient(app)

    # Job inexistente -> 404
    assert client.get("/api/render/no-existe/download").status_code == 404

    # Job aún en curso -> 409
    jobs._jobs["job-running"] = RenderJob(
        job_id="job-running",
        status="running",
        output_path=str(tmp_path / "pending.mp4"),
        started_at="2026-12-28T00:00:00Z",
    )
    assert client.get("/api/render/job-running/download").status_code == 409

    # Render real y descarga 200
    out_mp4 = tmp_path / "final_export.mp4"
    r_start = client.post("/api/render", json={"output_path": str(out_mp4), "quality": "draft"})
    assert r_start.status_code == 200
    job_id = r_start.json()["job"]["job_id"]

    deadline = time.time() + 25.0
    status = "running"
    while time.time() < deadline:
        st = client.get(f"/api/render/{job_id}").json()["job"]
        status = st["status"]
        if status != "running":
            break
        time.sleep(0.25)

    assert status == "completed"
    r_dl = client.get(f"/api/render/{job_id}/download")
    assert r_dl.status_code == 200
    assert r_dl.headers["content-type"] == "video/mp4"
    assert 'filename="final_export.mp4"' in r_dl.headers["content-disposition"]
    assert len(r_dl.content) > 1024
