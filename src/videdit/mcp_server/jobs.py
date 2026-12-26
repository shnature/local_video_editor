"""Gestor ligero de trabajos de renderizado en segundo plano para el servidor MCP."""

from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
import threading
import uuid

from videdit.exceptions import RenderError
from videdit.media.renderer import render_project
from videdit.models.presets import RenderQuality
from videdit.models.project import Project


@dataclass
class RenderJob:
    job_id: str
    status: str  # "running" | "completed" | "failed"
    output_path: str
    started_at: str
    finished_at: str | None = None
    duration: float | None = None
    width: int | None = None
    height: int | None = None
    fps: int | None = None
    error: str | None = None

    def to_dict(self) -> dict[str, object]:
        return {
            "job_id": self.job_id,
            "status": self.status,
            "output_path": self.output_path,
            "started_at": self.started_at,
            "finished_at": self.finished_at,
            "duration": self.duration,
            "width": self.width,
            "height": self.height,
            "fps": self.fps,
            "error": self.error,
        }


class RenderJobManager:
    """Ejecuta renders en hilos daemon y permite consultar su estado de forma segura."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._jobs: dict[str, RenderJob] = {}

    def submit(
        self,
        project: Project,
        project_path: Path,
        output_path: Path,
        quality: RenderQuality = RenderQuality.STANDARD,
    ) -> RenderJob:
        job_id = f"render-{uuid.uuid4().hex[:8]}"
        resolved_out = Path(output_path).resolve()
        # Clonamos el proyecto para que ediciones posteriores no alteren el render en curso.
        snapshot = Project.model_validate_json(project.model_dump_json())

        job = RenderJob(
            job_id=job_id,
            status="running",
            output_path=str(resolved_out),
            started_at=datetime.now(timezone.utc).isoformat(),
        )
        with self._lock:
            self._jobs[job_id] = job

        def _worker() -> None:
            try:
                result = render_project(
                    project=snapshot,
                    project_path=project_path,
                    output_path=resolved_out,
                    quality=quality,
                )
                with self._lock:
                    job.status = "completed"
                    job.duration = result.duration
                    job.width = result.width
                    job.height = result.height
                    job.fps = result.fps
                    job.finished_at = datetime.now(timezone.utc).isoformat()
            except Exception as exc:
                with self._lock:
                    job.status = "failed"
                    job.error = str(exc)
                    job.finished_at = datetime.now(timezone.utc).isoformat()

        thread = threading.Thread(target=_worker, name=job_id, daemon=True)
        thread.start()
        return job

    def get(self, job_id: str) -> RenderJob:
        with self._lock:
            job = self._jobs.get(job_id)
        if job is None:
            raise RenderError(f"No existe ningún trabajo de render con id '{job_id}'.")
        return job
