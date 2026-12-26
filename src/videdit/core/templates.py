"""Gestión de plantillas de estilo reutilizables guardadas globalmente en ~/.videdit/templates.json."""

import json
import os
from pathlib import Path
import re
import tempfile

from pydantic import BaseModel, Field, ValidationError

from videdit.core.editor import set_project_preset
from videdit.exceptions import ProjectError
from videdit.models.presets import (
    DEFAULT_FONT,
    ProjectPreset,
    SubtitleStylePreset,
    TextPosition,
)
from videdit.models.project import Project, TextStyle, Transition

_TEMPLATE_NAME_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,63}$")


class StyleTemplate(BaseModel):
    name: str = Field(min_length=1, max_length=64)
    description: str = ""
    preset: ProjectPreset | None = None
    fps: int | None = None
    subtitle_style: SubtitleStylePreset = SubtitleStylePreset.YOUTUBE_CLASSIC
    subtitle_burn_in: bool = True
    subtitle_font: str = DEFAULT_FONT
    text_style: TextStyle = Field(default_factory=TextStyle)
    text_position: TextPosition = TextPosition.TOP_SAFE
    default_transition: Transition | None = None


def default_templates_path() -> Path:
    """Ruta global por usuario para plantillas de estilo (~/.videdit/templates.json)."""
    return Path.home() / ".videdit" / "templates.json"


def _validate_name(name: str) -> str:
    cleaned = name.strip()
    if not _TEMPLATE_NAME_RE.match(cleaned):
        raise ProjectError(
            f"Nombre de plantilla inválido ('{name}'). Usa letras, números, '-', '_' o '.' (sin espacios)."
        )
    return cleaned


def load_templates(templates_path: Path | None = None) -> dict[str, StyleTemplate]:
    path = Path(templates_path).resolve() if templates_path is not None else default_templates_path().resolve()
    if not path.exists():
        return {}
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(raw, dict):
            raise ProjectError(f"El archivo de plantillas '{path}' debe contener un objeto JSON.")
        return {k: StyleTemplate.model_validate(v) for k, v in raw.items()}
    except (OSError, json.JSONDecodeError, ValidationError) as exc:
        raise ProjectError(f"No se pudo leer el archivo de plantillas '{path}': {exc}") from exc


def save_templates(templates: dict[str, StyleTemplate], templates_path: Path | None = None) -> Path:
    path = Path(templates_path).resolve() if templates_path is not None else default_templates_path().resolve()
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = {name: tpl.model_dump(mode="json") for name, tpl in sorted(templates.items())}
    text = json.dumps(payload, indent=2, ensure_ascii=False) + "\n"

    tmp_path: Path | None = None
    try:
        fd, tmp_name = tempfile.mkstemp(dir=str(path.parent), prefix=".templates.", suffix=".tmp")
        tmp_path = Path(tmp_name)
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as handle:
            handle.write(text)
        os.replace(tmp_path, path)
    except OSError as exc:
        if tmp_path is not None and tmp_path.exists():
            tmp_path.unlink(missing_ok=True)
        raise ProjectError(f"No se pudo guardar '{path}': {exc}") from exc
    return path


def save_style_template(
    project: Project,
    name: str,
    description: str = "",
    templates_path: Path | None = None,
) -> StyleTemplate:
    """Extrae el estilo actual del proyecto y lo guarda como plantilla reutilizable."""
    valid_name = _validate_name(name)
    templates = load_templates(templates_path)

    first_text = project.text_track[0] if project.text_track else None
    first_trans = next((c.transition_out for c in project.video_track if c.transition_out is not None), None)

    tpl = StyleTemplate(
        name=valid_name,
        description=description.strip(),
        preset=project.settings.preset,
        fps=project.settings.fps,
        subtitle_style=project.subtitles.style_preset,
        subtitle_burn_in=project.subtitles.burn_in,
        subtitle_font=project.subtitles.font or DEFAULT_FONT,
        text_style=first_text.style.model_copy() if first_text else TextStyle(),
        text_position=first_text.position if first_text else TextPosition.TOP_SAFE,
        default_transition=first_trans.model_copy() if first_trans else None,
    )
    templates[valid_name] = tpl
    save_templates(templates, templates_path)
    return tpl


def list_style_templates(templates_path: Path | None = None) -> list[StyleTemplate]:
    templates = load_templates(templates_path)
    return list(templates.values())


def delete_style_template(name: str, templates_path: Path | None = None) -> StyleTemplate:
    valid_name = _validate_name(name)
    templates = load_templates(templates_path)
    if valid_name not in templates:
        raise ProjectError(f"No existe ninguna plantilla de estilo llamada '{valid_name}'.")
    removed = templates.pop(valid_name)
    save_templates(templates, templates_path)
    return removed


def apply_style_template(
    project: Project,
    name: str,
    apply_preset: bool = False,
    apply_to_existing_texts: bool = True,
    templates_path: Path | None = None,
) -> StyleTemplate:
    """Aplica una plantilla guardada a un proyecto (subtítulos, textos y opcionalmente preset)."""
    valid_name = _validate_name(name)
    templates = load_templates(templates_path)
    tpl = templates.get(valid_name)
    if tpl is None:
        raise ProjectError(f"No existe ninguna plantilla de estilo llamada '{valid_name}'.")

    if apply_preset and tpl.preset is not None:
        set_project_preset(project, tpl.preset, fps=tpl.fps)

    project.subtitles.style_preset = tpl.subtitle_style
    project.subtitles.burn_in = tpl.subtitle_burn_in
    project.subtitles.font = tpl.subtitle_font

    if apply_to_existing_texts:
        for overlay in project.text_track:
            overlay.style = tpl.text_style.model_copy()

    return tpl
