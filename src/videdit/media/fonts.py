"""Catálogo y descubrimiento de fuentes disponibles en Windows y carpetas fonts/ locales."""

import os
from pathlib import Path

from videdit.models.presets import DEFAULT_FONT

# Mapa curado de familias de fuentes comunes en Windows (nombre -> prefijos de archivo .ttf/.otf/.ttc)
WINDOWS_CURATED_FONTS: dict[str, tuple[str, ...]] = {
    "Segoe UI": ("segoeui",),
    "Arial": ("arial",),
    "Calibri": ("calibri",),
    "Cambria": ("cambria",),
    "Candara": ("candara",),
    "Comic Sans MS": ("comic",),
    "Consolas": ("consola",),
    "Constantia": ("constan",),
    "Corbel": ("corbel",),
    "Courier New": ("cour",),
    "Franklin Gothic Medium": ("framd",),
    "Gabriola": ("gabriola",),
    "Georgia": ("georgia",),
    "Impact": ("impact",),
    "Lucida Console": ("lucon",),
    "Palatino Linotype": ("pala",),
    "Tahoma": ("tahoma",),
    "Times New Roman": ("times",),
    "Trebuchet MS": ("trebuc",),
    "Verdana": ("verdana",),
}

_FONT_EXTENSIONS = {".ttf", ".otf", ".ttc"}


def _system_font_dirs() -> list[Path]:
    dirs: list[Path] = []
    win_dir = os.environ.get("WINDIR") or r"C:\Windows"
    sys_fonts = Path(win_dir) / "Fonts"
    if sys_fonts.is_dir():
        dirs.append(sys_fonts)

    local_app_data = os.environ.get("LOCALAPPDATA")
    if local_app_data:
        user_fonts = Path(local_app_data) / "Microsoft" / "Windows" / "Fonts"
        if user_fonts.is_dir():
            dirs.append(user_fonts)
    return dirs


def find_custom_fonts_dir(project_path: Path | None = None) -> Path | None:
    """Devuelve la primera carpeta 'fonts/' con archivos de fuente (.ttf/.otf/.ttc) si existe."""
    candidates: list[Path] = []
    if project_path is not None:
        candidates.append(Path(project_path).resolve().parent / "fonts")
    # Carpeta 'fonts/' opcional en la raíz del workspace/cwd actual
    candidates.append(Path.cwd() / "fonts")

    for folder in candidates:
        if folder.is_dir() and any(
            p.suffix.lower() in _FONT_EXTENSIONS for p in folder.iterdir() if p.is_file()
        ):
            return folder.resolve()
    return None


def list_available_fonts(project_path: Path | None = None) -> dict[str, list[str]]:
    """Lista las fuentes del sistema detectadas y las fuentes personalizadas en carpeta fonts/."""
    installed_stems: set[str] = set()
    for folder in _system_font_dirs():
        try:
            for item in folder.iterdir():
                if item.is_file() and item.suffix.lower() in _FONT_EXTENSIONS:
                    installed_stems.add(item.stem.lower())
        except OSError:
            continue

    system_fonts: list[str] = []
    for family, prefixes in WINDOWS_CURATED_FONTS.items():
        if not installed_stems or any(
            stem.startswith(prefix) for stem in installed_stems for prefix in prefixes
        ):
            system_fonts.append(family)

    if DEFAULT_FONT not in system_fonts:
        system_fonts.insert(0, DEFAULT_FONT)

    custom_fonts: list[str] = []
    custom_dir = find_custom_fonts_dir(project_path)
    if custom_dir is not None:
        for item in sorted(custom_dir.iterdir()):
            if item.is_file() and item.suffix.lower() in _FONT_EXTENSIONS:
                custom_fonts.append(item.stem)

    return {
        "default": [DEFAULT_FONT],
        "system": system_fonts,
        "custom": custom_fonts,
        "custom_dir": [str(custom_dir)] if custom_dir else [],
    }
