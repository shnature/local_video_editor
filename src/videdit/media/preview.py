"""Extracción de fotogramas de verificación (render_preview_frame) con encuadre, transiciones y ASS."""

import os
from pathlib import Path
import subprocess
import tempfile

from videdit.core.timeline import compute_timeline
from videdit.exceptions import RenderError
from videdit.media.ass_generator import project_needs_ass, write_ass_file
from videdit.media.binaries import find_binary
from videdit.media.compiler import build_video_graph
from videdit.media.fonts import find_custom_fonts_dir
from videdit.models.project import Project


def render_preview_frame(
    project: Project,
    project_path: Path,
    at_seconds: float,
    output_path: Path,
    ffmpeg_bin: Path | None = None,
) -> Path:
    """Extrae un único fotograma PNG/JPG del timeline en el instante at_seconds."""
    if not project.video_track:
        raise RenderError("No se puede extraer un fotograma de un proyecto vacío (sin clips).")

    _, total_duration = compute_timeline(project)
    if at_seconds < 0 or at_seconds > total_duration + 1e-6:
        raise RenderError(
            f"El tiempo solicitado ({at_seconds:.2f}s) está fuera de la duración del proyecto "
            f"(0.00s–{total_duration:.2f}s)."
        )

    # Si piden el extremo exacto final, retrocedemos medio frame para evitar EOF vacío en FFmpeg.
    frame_step = 1.0 / max(1, project.settings.fps)
    target_time = min(at_seconds, max(0.0, total_duration - frame_step))

    binary = ffmpeg_bin or find_binary("ffmpeg")
    resolved_output = Path(output_path).resolve()
    resolved_output.parent.mkdir(parents=True, exist_ok=True)

    temp_ass_path: Path | None = None
    fonts_dir: Path | None = None

    try:
        if project_needs_ass(project):
            fd, tmp_name = tempfile.mkstemp(prefix="videdit_preview_", suffix=".ass")
            os.close(fd)
            temp_ass_path = write_ass_file(project, Path(tmp_name))
            fonts_dir = find_custom_fonts_dir(project_path)

        input_args, filter_parts, final_v, _, _ = build_video_graph(
            project=project,
            project_path=project_path,
            include_audio=False,
            output_path=resolved_output,
            ass_path=temp_ass_path,
            fonts_dir=fonts_dir,
        )

        filter_complex = ";".join(filter_parts)
        cmd = [
            str(binary),
            "-hide_banner",
            "-y",
            *input_args,
            "-filter_complex",
            filter_complex,
            "-map",
            final_v,
            "-ss",
            f"{target_time:.6f}",
            "-frames:v",
            "1",
            str(resolved_output),
        ]

        result = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            shell=False,
        )
        if result.returncode != 0 or not resolved_output.is_file():
            stderr_lines = [line for line in (result.stderr or "").splitlines() if line.strip()]
            tail = (
                "\n".join(stderr_lines[-10:])
                if stderr_lines
                else "FFmpeg no pudo generar el fotograma de previsualización."
            )
            raise RenderError(f"Error al extraer el fotograma en {at_seconds:.2f}s:\n{tail}")

        return resolved_output
    finally:
        if temp_ass_path is not None and temp_ass_path.exists():
            temp_ass_path.unlink(missing_ok=True)
