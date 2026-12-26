"""Pruebas de integración multimedia reales con ffmpeg y ffprobe."""

from pathlib import Path
import subprocess

import pytest

from videdit.core.editor import add_clip, create_project, import_media, move_clip, split_clip, trim_clip
from videdit.exceptions import MediaError
from videdit.media.binaries import find_binary
from videdit.media.probe import probe_media
from videdit.media.renderer import render_project
from videdit.models.presets import FitMode, MediaType, ProjectPreset, RenderQuality


def _generate_synthetic_assets(base_dir: Path) -> tuple[Path, Path, Path]:
    ffmpeg = str(find_binary("ffmpeg"))
    base_dir.mkdir(parents=True, exist_ok=True)

    video_16_9 = base_dir / "video horizontal.mp4"
    video_9_16_mute = base_dir / "video vertical mudo.mp4"
    image_png = base_dir / "portada.png"

    subprocess.run(
        [
            ffmpeg, "-y",
            "-f", "lavfi", "-i", "testsrc=duration=2.0:size=640x360:rate=30",
            "-f", "lavfi", "-i", "sine=frequency=440:duration=2.0",
            "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac",
            str(video_16_9),
        ],
        check=True,
        capture_output=True,
    )
    subprocess.run(
        [
            ffmpeg, "-y",
            "-f", "lavfi", "-i", "color=c=blue:s=360x640:d=1.5:r=25",
            "-c:v", "libx264", "-pix_fmt", "yuv420p",
            str(video_9_16_mute),
        ],
        check=True,
        capture_output=True,
    )
    subprocess.run(
        [
            ffmpeg, "-y",
            "-f", "lavfi", "-i", "color=c=green:s=640x360:d=0.1",
            "-frames:v", "1",
            str(image_png),
        ],
        check=True,
        capture_output=True,
    )
    return video_16_9, video_9_16_mute, image_png


def test_probe_media_real_files_and_errors(tmp_path: Path) -> None:
    v16, v9, img = _generate_synthetic_assets(tmp_path / "media")

    a1 = probe_media(v16)
    assert a1.type == MediaType.VIDEO
    assert (a1.width, a1.height) == (640, 360)
    assert a1.has_audio is True
    assert a1.duration == pytest.approx(2.0, abs=0.15)

    a2 = probe_media(v9)
    assert a2.type == MediaType.VIDEO
    assert (a2.width, a2.height) == (360, 640)
    assert a2.has_audio is False

    a3 = probe_media(img)
    assert a3.type == MediaType.IMAGE
    assert (a3.width, a3.height) == (640, 360)
    assert a3.duration is None

    bad_ext = tmp_path / "doc.txt"
    bad_ext.write_text("hola", encoding="utf-8")
    with pytest.raises(MediaError):
        probe_media(bad_ext)


@pytest.mark.parametrize(
    ("preset", "expected_size"),
    [
        (ProjectPreset.YOUTUBE_1080P, (1920, 1080)),
        (ProjectPreset.INSTAGRAM_REELS, (1080, 1920)),
    ],
)
def test_render_end_to_end_16_9_and_9_16(
    tmp_path: Path,
    preset: ProjectPreset,
    expected_size: tuple[int, int],
) -> None:
    proj_dir = tmp_path / f"proyecto {preset.value}"
    v16, v9, img = _generate_synthetic_assets(proj_dir / "clips")
    orig_sizes = {p: p.stat().st_size for p in (v16, v9, img)}

    project_path = proj_dir / "project.json"
    project = create_project(project_path, preset=preset, fps=30)

    m1, _, _ = import_media(project, project_path, v16)
    m2, _, _ = import_media(project, project_path, v9)
    m3, _, _ = import_media(project, project_path, img)

    c1 = add_clip(project, m1, source_in=0.2, source_out=1.4, fit_mode=FitMode.COVER)  # 1.2s
    trim_clip(project, c1.id, source_in=0.2, source_out=1.2)  # 1.0s
    split_clip(project, c1.id, at_seconds=0.5)  # 0.5s + 0.5s
    c_mute = add_clip(project, m2, source_in=0.0, source_out=0.8, fit_mode=FitMode.FIT)  # 0.8s
    add_clip(project, m3, duration=0.7, fit_mode=FitMode.BLUR_BG)  # 0.7s
    move_clip(project, c_mute.id, 0)  # total = 0.8 + 0.5 + 0.5 + 0.7 = 2.5s

    out_mp4 = proj_dir / "exports" / "resultado.mp4"
    result = render_project(project, project_path, out_mp4, quality=RenderQuality.DRAFT)

    assert result.output_path.is_file()
    probed = probe_media(result.output_path)
    assert (probed.width, probed.height) == expected_size
    assert probed.fps == pytest.approx(30.0, abs=0.5)
    assert probed.has_audio is True
    assert probed.duration == pytest.approx(2.5, abs=0.15)

    # Edición estrictamente no destructiva
    for path, orig_size in orig_sizes.items():
        assert path.stat().st_size == orig_size
