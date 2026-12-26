"""Carga, guardado atómico y gestión de rutas relativas/absolutas de project.json."""

import os
import tempfile
from pathlib import Path

from pydantic import ValidationError

from videdit.exceptions import ProjectError
from videdit.models.project import Project


def format_media_path(media_path: Path, project_path: Path) -> str:
    """Devuelve ruta relativa POSIX si el archivo está dentro de la carpeta del proyecto; si no, absoluta."""
    resolved_media = media_path.resolve()
    project_dir = project_path.resolve().parent
    if resolved_media.is_relative_to(project_dir):
        return resolved_media.relative_to(project_dir).as_posix()
    return str(resolved_media)


def resolve_media_path(stored_path: str, project_path: Path) -> Path:
    """Resuelve una ruta guardada en project.json (relativa o absoluta) a un Path absoluto."""
    candidate = Path(stored_path)
    if candidate.is_absolute():
        return candidate.resolve()
    return (project_path.resolve().parent / candidate).resolve()


def load_project(project_path: Path) -> Project:
    """Carga y valida un archivo project.json desde disco."""
    path = Path(project_path)
    if not path.exists():
        raise ProjectError(f"No se encontró el archivo de proyecto: {path}")
    if not path.is_file():
        raise ProjectError(f"La ruta del proyecto no es un archivo válido: {path}")

    try:
        raw_content = path.read_text(encoding="utf-8")
    except OSError as exc:
        raise ProjectError(f"No se pudo leer el archivo de proyecto '{path}': {exc}") from exc

    try:
        return Project.model_validate_json(raw_content)
    except ValidationError as exc:
        raise ProjectError(f"El archivo de proyecto '{path}' tiene un formato inválido:\n{exc}") from exc


def save_project(project: Project, project_path: Path) -> None:
    """Guarda project.json de forma atómica (archivo temporal en el mismo directorio + os.replace)."""
    path = Path(project_path).resolve()
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = project.model_dump_json(indent=2) + "\n"

    tmp_path: Path | None = None
    try:
        fd, tmp_name = tempfile.mkstemp(
            dir=str(path.parent),
            prefix=f".{path.name}.",
            suffix=".tmp",
        )
        tmp_path = Path(tmp_name)
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as handle:
            handle.write(payload)
        os.replace(tmp_path, path)
    except OSError as exc:
        if tmp_path is not None and tmp_path.exists():
            tmp_path.unlink(missing_ok=True)
        raise ProjectError(f"No se pudo guardar el proyecto en '{path}': {exc}") from exc
