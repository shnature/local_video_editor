"""Ejecución controlada del renderizado MP4 mediante FFmpeg."""

from dataclasses import dataclass
from pathlib import Path
import subprocess

from videdit.core.timeline import compute_timeline
from videdit.exceptions import RenderError
from videdit.media.compiler import build_render_command
from videdit.models.presets import RenderQuality
from videdit.models.project import Project


@dataclass(frozen=True)
class RenderResult:
    output_path: Path
    duration: float
    width: int
    height: int
    fps: int
    command: list[str]


def render_project(
    project: Project,
    project_path: Path,
    output_path: Path,
    quality: RenderQuality = RenderQuality.STANDARD,
    ffmpeg_bin: Path | None = None,
) -> RenderResult:
    """Renderiza el proyecto a un archivo MP4 y devuelve los metadatos de salida."""
    resolved_output = Path(output_path).resolve()
    cmd = build_render_command(
        project=project,
        project_path=project_path,
        output_path=resolved_output,
        quality=quality,
        ffmpeg_bin=ffmpeg_bin,
    )

    resolved_output.parent.mkdir(parents=True, exist_ok=True)
    result = subprocess.run(
        cmd,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        shell=False,
    )
    if result.returncode != 0:
        stderr_lines = [line for line in (result.stderr or "").splitlines() if line.strip()]
        tail = "\n".join(stderr_lines[-8:]) if stderr_lines else "FFmpeg falló sin salida de error."
        raise RenderError(f"Error al renderizar el video con FFmpeg:\n{tail}")

    _, total_duration = compute_timeline(project)
    return RenderResult(
        output_path=resolved_output,
        duration=total_duration,
        width=project.settings.width,
        height=project.settings.height,
        fps=project.settings.fps,
        command=cmd,
    )
