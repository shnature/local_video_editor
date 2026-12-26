"""Resolución segura de binarios locales ffmpeg y ffprobe en Windows y otros sistemas."""

import os
import shutil
from pathlib import Path

from videdit.exceptions import BinaryNotFoundError

_ENV_VARS = {
    "ffmpeg": "FFMPEG_PATH",
    "ffprobe": "FFPROBE_PATH",
}


def _find_winget_binary(name: str) -> Path | None:
    """Busca el binario en los enlaces/paquetes de WinGet en Windows si el PATH aún no se recargó."""
    local_app_data = os.environ.get("LOCALAPPDATA")
    if not local_app_data:
        return None

    exe_name = f"{name}.exe"
    winget_link = Path(local_app_data) / "Microsoft" / "WinGet" / "Links" / exe_name
    if winget_link.is_file():
        return winget_link

    packages_dir = Path(local_app_data) / "Microsoft" / "WinGet" / "Packages"
    if packages_dir.is_dir():
        for match in packages_dir.glob(f"*FFmpeg*/**/bin/{exe_name}"):
            if match.is_file():
                return match
    return None


def find_binary(name: str) -> Path:
    """Localiza ffmpeg o ffprobe usando variable de entorno, PATH o ubicación estándar de WinGet."""
    if name not in _ENV_VARS:
        raise ValueError(f"Binario no soportado: {name}")

    env_var = _ENV_VARS[name]
    env_value = os.environ.get(env_var)
    if env_value:
        candidate = Path(env_value)
        if candidate.is_file():
            return candidate
        raise BinaryNotFoundError(
            f"La variable de entorno {env_var} apunta a un archivo inexistente: {candidate}"
        )

    which_path = shutil.which(name)
    if which_path:
        return Path(which_path)

    winget_path = _find_winget_binary(name)
    if winget_path:
        return winget_path

    raise BinaryNotFoundError(
        f"No se encontró '{name}' en el sistema. Instálalo con "
        f"'winget install --id Gyan.FFmpeg -e' o define la variable de entorno {env_var}."
    )
