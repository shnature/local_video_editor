"""Ejecución controlada del renderizado MP4 mediante FFmpeg (con gestión temporal de .ass)."""

from dataclasses import dataclass
from pathlib import Path
import subprocess
import tempfile

from videdit.core.timeline import compute_timeline
from videdit.exceptions import RenderError
from videdit.media.ass_generator import project_needs_ass, write_ass_file
from videdit.media.compiler import build_render_command
from videdit.media.fonts import find_custom_fonts_dir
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
    resolved_output.parent.mkdir(parents=True, exist_ok=True)

    temp_ass_path: Path | None = None
    fonts_dir: Path | None = None

    try:
        if project_needs_ass(project):
            fd, tmp_name = tempfile.mkstemp(prefix="videdit_", suffix=".ass")
            # Cerramos el descriptor antes de reescribir en UTF-8 en Windows
            import os

            os.close(fd)
            temp_ass_path = write_ass_file(project, Path(tmp_name))
            fonts_dir = find_custom_fonts_dir(project_path)

        cmd = build_render_command(
            project=project,
            project_path=project_path,
            output_path=resolved_output,
            quality=quality,
            ffmpeg_bin=ffmpeg_bin,
            ass_path=temp_ass_path,
            fonts_dir=fonts_dir,
        )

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
            tail = (
                "\n".join(stderr_lines[-10:])
                if stderr_lines
                else "FFmpeg falló sin salida de error."
            )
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
    finally:
        if temp_ass_path is not None and temp_ass_path.exists():
            temp_ass_path.unlink(missing_ok=True)
