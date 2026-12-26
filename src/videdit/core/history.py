"""Historial undo/redo en memoria y gestión de sesión de proyecto para el servidor MCP."""

from collections.abc import Callable
from pathlib import Path
from typing import TypeVar

from videdit.core.editor import create_project
from videdit.core.storage import load_project, save_project
from videdit.exceptions import ProjectError
from videdit.models.presets import ProjectPreset
from videdit.models.project import Project

T = TypeVar("T")


class ProjectHistory:
    """Pila de snapshots JSON para deshacer y rehacer cambios en memoria."""

    def __init__(self, max_steps: int = 50) -> None:
        if max_steps < 1:
            raise ValueError("max_steps debe ser al menos 1.")
        self.max_steps = max_steps
        self._undo_stack: list[str] = []
        self._redo_stack: list[str] = []

    @property
    def can_undo(self) -> bool:
        return len(self._undo_stack) > 0

    @property
    def can_redo(self) -> bool:
        return len(self._redo_stack) > 0

    @property
    def undo_count(self) -> int:
        return len(self._undo_stack)

    @property
    def redo_count(self) -> int:
        return len(self._redo_stack)

    def push(self, project: Project) -> None:
        """Guarda un snapshot previo a una mutación y limpia redo_stack."""
        self._undo_stack.append(project.model_dump_json())
        if len(self._undo_stack) > self.max_steps:
            self._undo_stack.pop(0)
        self._redo_stack.clear()

    def pop_last_undo(self) -> None:
        """Descarta el último snapshot guardado (útil si una mutación falló)."""
        if self._undo_stack:
            self._undo_stack.pop()

    def undo(self, current: Project) -> Project:
        """Restaura el estado anterior y guarda el actual en redo_stack."""
        if not self._undo_stack:
            raise ProjectError("No hay cambios para deshacer.")
        previous_json = self._undo_stack.pop()
        self._redo_stack.append(current.model_dump_json())
        return Project.model_validate_json(previous_json)

    def redo(self, current: Project) -> Project:
        """Restaura el estado siguiente desde redo_stack."""
        if not self._redo_stack:
            raise ProjectError("No hay cambios para rehacer.")
        next_json = self._redo_stack.pop()
        self._undo_stack.append(current.model_dump_json())
        if len(self._undo_stack) > self.max_steps:
            self._undo_stack.pop(0)
        return Project.model_validate_json(next_json)

    def clear(self) -> None:
        self._undo_stack.clear()
        self._redo_stack.clear()


class ProjectSession:
    """Mantiene el proyecto activo en la sesión MCP junto con su historial undo/redo."""

    def __init__(self, max_history: int = 50) -> None:
        self.project_path: Path | None = None
        self.project: Project | None = None
        self.history = ProjectHistory(max_steps=max_history)

    def create(
        self,
        project_path: Path,
        preset: ProjectPreset = ProjectPreset.YOUTUBE_1080P,
        name: str | None = None,
        fps: int = 30,
    ) -> tuple[Path, Project]:
        resolved = Path(project_path).resolve()
        project = create_project(resolved, preset=preset, name=name, fps=fps)
        self.project_path = resolved
        self.project = project
        self.history.clear()
        return resolved, project

    def open(self, project_path: Path) -> tuple[Path, Project]:
        resolved = Path(project_path).resolve()
        project = load_project(resolved)
        self.project_path = resolved
        self.project = project
        self.history.clear()
        return resolved, project

    def resolve(self, project_path: str | Path | None = None) -> tuple[Path, Project]:
        if project_path is not None:
            resolved = Path(project_path).resolve()
            if self.project_path != resolved or self.project is None:
                return self.open(resolved)
            return self.project_path, self.project

        if self.project_path is None or self.project is None:
            raise ProjectError(
                "No hay ningún proyecto abierto en la sesión. "
                "Usa 'create_project' o 'open_project', o indica 'project_path'."
            )
        return self.project_path, self.project

    def mutate(
        self,
        project_path: str | Path | None,
        fn: Callable[[Project, Path, list[str]], T],
    ) -> tuple[T, list[str], Path, Project]:
        """Ejecuta una mutación con snapshot previo, rollback si falla y guardado atómico si triunfa."""
        path, project = self.resolve(project_path)
        snapshot = project.model_dump_json()
        self.history.push(project)
        warnings: list[str] = []
        try:
            result = fn(project, path, warnings)
        except Exception:
            # Restauramos el estado en memoria sin dejar snapshots huérfanos
            self.project = Project.model_validate_json(snapshot)
            self.history.pop_last_undo()
            raise

        save_project(project, path)
        return result, warnings, path, project

    def undo(self, project_path: str | Path | None = None) -> tuple[Path, Project]:
        path, project = self.resolve(project_path)
        restored = self.history.undo(project)
        self.project = restored
        save_project(restored, path)
        return path, restored

    def redo(self, project_path: str | Path | None = None) -> tuple[Path, Project]:
        path, project = self.resolve(project_path)
        restored = self.history.redo(project)
        self.project = restored
        save_project(restored, path)
        return path, restored
