"""Pruebas end-to-end de la CLI videdit (RF-19)."""

from pathlib import Path
import subprocess

from videdit.cli import main
from videdit.media.binaries import find_binary
from videdit.media.probe import probe_media


def test_cli_full_workflow(tmp_path: Path, capsys) -> None:
    ffmpeg = str(find_binary("ffmpeg"))
    clip_path = tmp_path / "entrada.mp4"
    subprocess.run(
        [
            ffmpeg, "-y",
            "-f", "lavfi", "-i", "testsrc=duration=1.5:size=640x360:rate=30",
            "-f", "lavfi", "-i", "sine=frequency=440:duration=1.5",
            "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac",
            str(clip_path),
        ],
        check=True,
        capture_output=True,
    )

    proj = tmp_path / "project.json"
    out = tmp_path / "final.mp4"

    assert main(["init", str(proj), "--preset", "instagram_reels"]) == 0
    assert main(["inspect", str(clip_path)]) == 0
    assert main(["media", "add", str(proj), str(clip_path)]) == 0
    assert main(["media", "list", str(proj)]) == 0
    assert main(["clip", "add", str(proj), "m1", "--in", "0.0", "--out", "1.2", "--fit", "blur_bg"]) == 0
    assert main(["clip", "split", str(proj), "c1", "--at", "0.6"]) == 0
    assert main(["clip", "move", str(proj), "c2", "--to", "0"]) == 0
    assert main(["clip", "update", str(proj), "c1", "--muted"]) == 0
    assert main(["summary", str(proj)]) == 0
    assert main(["render", str(proj), "--out", str(out), "--quality", "draft"]) == 0

    assert out.is_file()
    probed = probe_media(out)
    assert (probed.width, probed.height) == (1080, 1920)
    assert probed.has_audio is True

    # Error controlado devuelve código 1 y mensaje en stderr
    assert main(["clip", "remove", str(proj), "c999"]) == 1
    captured = capsys.readouterr()
    assert "Error:" in captured.err
