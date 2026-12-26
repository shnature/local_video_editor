"""Pruebas de integración reales de Fase 2 con FFmpeg/FFprobe (xfade, amix, ASS y preview)."""

from pathlib import Path
import subprocess

import pytest

from videdit.cli import main
from videdit.core.editor import (
    add_audio_clip,
    add_clip,
    add_subtitle,
    add_text,
    create_project,
    import_media,
    set_subtitle_style,
    set_transition,
)
from videdit.exceptions import RenderError
from videdit.media.binaries import find_binary
from videdit.media.preview import render_preview_frame
from videdit.media.probe import probe_media
from videdit.media.renderer import render_project
from videdit.models.presets import (
    FitMode,
    ProjectPreset,
    RenderQuality,
    SubtitleStylePreset,
    TextPosition,
    TransitionType,
)


def _create_phase2_assets(folder: Path) -> tuple[Path, Path, Path]:
    ffmpeg = str(find_binary("ffmpeg"))
    folder.mkdir(parents=True, exist_ok=True)
    v1 = folder / "escena 1.mp4"
    v2 = folder / "escena 2.mp4"
    bgm = folder / "musica fondo.wav"

    subprocess.run(
        [
            ffmpeg, "-y",
            "-f", "lavfi", "-i", "color=c=#1e3a5f:s=640x360:d=2.0:r=30",
            "-f", "lavfi", "-i", "sine=frequency=440:duration=2.0",
            "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac",
            str(v1),
        ],
        check=True,
        capture_output=True,
    )
    subprocess.run(
        [
            ffmpeg, "-y",
            "-f", "lavfi", "-i", "color=c=#2e5f3a:s=360x640:d=2.0:r=25",
            "-f", "lavfi", "-i", "sine=frequency=660:duration=2.0",
            "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac",
            str(v2),
        ],
        check=True,
        capture_output=True,
    )
    subprocess.run(
        [
            ffmpeg, "-y",
            "-f", "lavfi", "-i", "sine=frequency=220:duration=6.0",
            str(bgm),
        ],
        check=True,
        capture_output=True,
    )
    return v1, v2, bgm


@pytest.mark.parametrize(
    ("preset", "sub_style", "expected_size"),
    [
        (ProjectPreset.YOUTUBE_1080P, SubtitleStylePreset.YOUTUBE_CLASSIC, (1920, 1080)),
        (ProjectPreset.INSTAGRAM_REELS, SubtitleStylePreset.REELS_BOLD, (1080, 1920)),
    ],
)
def test_phase2_render_transitions_audio_ass_and_preview(
    tmp_path: Path,
    preset: ProjectPreset,
    sub_style: SubtitleStylePreset,
    expected_size: tuple[int, int],
) -> None:
    proj_dir = tmp_path / f"proyecto fase 2 {preset.value}"
    v1, v2, bgm = _create_phase2_assets(proj_dir / "media")
    proj_path = proj_dir / "project.json"

    proj = create_project(proj_path, preset=preset, fps=30)
    m1, _, _ = import_media(proj, proj_path, v1)
    m2, _, _ = import_media(proj, proj_path, v2)
    m3, _, _ = import_media(proj, proj_path, bgm)

    # 3 clips: 1.5s + 1.5s + 1.2s con 2 transiciones (0.4s y 0.3s) -> total = 3.5s
    c1 = add_clip(proj, m1, source_in=0.0, source_out=1.5, fit_mode=FitMode.COVER, fade_in=0.2)
    c2 = add_clip(proj, m2, source_in=0.0, source_out=1.5, fit_mode=FitMode.BLUR_BG)
    add_clip(proj, m1, source_in=0.3, source_out=1.5, fit_mode=FitMode.FIT, fade_out=0.2)

    set_transition(proj, c1.id, TransitionType.CROSSFADE, duration=0.4)
    set_transition(proj, c2.id, TransitionType.SLIDE_LEFT, duration=0.3)

    # Música de fondo más larga que el video (6s > 3.5s): debe recortarse a 3.5s
    add_audio_clip(proj, m3, start_at=0.2, source_in=0.0, source_out=5.5, volume=0.15, fade_in=0.3, fade_out=0.4)

    add_text(
        proj,
        "Título de prueba — ¡Ñoño!",
        start=0.0,
        end=3.5,
        position=TextPosition.TOP_SAFE,
        bg_color="#000000AA",
    )
    add_subtitle(proj, start=0.1, end=3.4, text="Subtítulo legible en español\ncon segunda línea.")
    set_subtitle_style(proj, style_preset=sub_style, burn_in=True)

    # Preview frame en medio de la primera transición (t=1.3s) y en extremo final (t=3.5s)
    frame_mid = render_preview_frame(proj, proj_path, at_seconds=1.3, output_path=proj_dir / "mid.png")
    frame_end = render_preview_frame(proj, proj_path, at_seconds=3.5, output_path=proj_dir / "end.png")
    assert frame_mid.is_file() and frame_mid.stat().st_size > 1000
    assert frame_end.is_file() and frame_end.stat().st_size > 1000

    probed_frame = probe_media(frame_mid)
    assert (probed_frame.width, probed_frame.height) == expected_size

    with pytest.raises(RenderError):
        render_preview_frame(proj, proj_path, at_seconds=9.9, output_path=proj_dir / "bad.png")

    # Render final MP4
    out_mp4 = proj_dir / "exportado final.mp4"
    result = render_project(proj, proj_path, out_mp4, quality=RenderQuality.DRAFT)
    assert result.output_path.is_file()

    probed = probe_media(result.output_path)
    assert (probed.width, probed.height) == expected_size
    assert probed.fps == pytest.approx(30.0, abs=0.5)
    assert probed.has_audio is True
    assert probed.duration == pytest.approx(3.5, abs=0.18)


def test_cli_phase2_commands_workflow(tmp_path: Path) -> None:
    v1, v2, bgm = _create_phase2_assets(tmp_path / "assets")
    proj = tmp_path / "project.json"
    srt = tmp_path / "input.srt"
    srt.write_text("1\n00:00:00,100 --> 00:00:01,500\nHola desde CLI\n", encoding="utf-8")

    assert main(["fonts"]) == 0
    assert main(["init", str(proj), "--preset", "instagram_reels"]) == 0
    assert main(["media", "add", str(proj), str(v1)]) == 0
    assert main(["media", "add", str(proj), str(v2)]) == 0
    assert main(["media", "add", str(proj), str(bgm)]) == 0
    assert main(["clip", "add", str(proj), "m1", "--in", "0", "--out", "1.2"]) == 0
    assert main(["clip", "add", str(proj), "m2", "--in", "0", "--out", "1.2"]) == 0
    assert main(["transition", "set", str(proj), "c1", "--type", "crossfade", "--duration", "0.3"]) == 0
    assert main(["audio", "add", str(proj), "m3", "--start-at", "0.0", "--volume", "0.15"]) == 0
    assert main(["audio", "list", str(proj)]) == 0
    assert main(["text", "add", str(proj), "--text", "Mi Reel", "--start", "0", "--end", "2", "--position", "top_safe"]) == 0
    assert main(["text", "list", str(proj)]) == 0
    assert main(["subtitle", "import", str(proj), str(srt)]) == 0
    assert main(["subtitle", "style", str(proj), "--preset", "reels_bold", "--burn-in"]) == 0
    assert main(["subtitle", "list", str(proj)]) == 0
    assert main(["subtitle", "export", str(proj), "--out", str(tmp_path / "exported.srt")]) == 0
    assert main(["summary", str(proj)]) == 0
    assert main(["preview", str(proj), "--at", "0.8", "--out", str(tmp_path / "frame.png")]) == 0
    assert (tmp_path / "frame.png").is_file()
    assert (tmp_path / "exported.srt").is_file()
