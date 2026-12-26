"""Instalador idempotente del plugin local de Google Antigravity."""

import json
from pathlib import Path
import shutil

from videdit.exceptions import ProjectError

DEFAULT_PLUGIN_DIR_NAME = "local-video-editor"


def default_plugin_target_dir() -> Path:
    """Devuelve ~/.gemini/config/plugins/local-video-editor."""
    return Path.home() / ".gemini" / "config" / "plugins" / DEFAULT_PLUGIN_DIR_NAME


def find_repo_root() -> Path:
    """Localiza la raíz del repositorio que contiene antigravity-plugin/."""
    # src/videdit/mcp_server/plugin_installer.py -> parents[3] == repo root
    candidate = Path(__file__).resolve().parents[3]
    if (candidate / "antigravity-plugin" / "plugin.json").is_file():
        return candidate
    cwd = Path.cwd().resolve()
    if (cwd / "antigravity-plugin" / "plugin.json").is_file():
        return cwd
    raise ProjectError(
        "No se encontró la carpeta 'antigravity-plugin/' en el repositorio local."
    )


def install_antigravity_plugin(
    target_dir: Path | None = None,
    repo_root: Path | None = None,
) -> Path:
    """Instala o actualiza el plugin en target_dir sustituyendo ${REPO_ROOT} en mcp_config.json."""
    root = Path(repo_root).resolve() if repo_root is not None else find_repo_root()
    source_dir = root / "antigravity-plugin"
    if not (source_dir / "plugin.json").is_file():
        raise ProjectError(f"No se encontró plugin.json en: {source_dir}")

    dest = Path(target_dir).resolve() if target_dir is not None else default_plugin_target_dir().resolve()
    dest.parent.mkdir(parents=True, exist_ok=True)

    # Copia idempotente sobre instalación previa
    if dest.exists():
        shutil.rmtree(dest)
    shutil.copytree(source_dir, dest)

    # Resolvemos ${REPO_ROOT} en mcp_config.json para que funcione desde cualquier workspace
    mcp_cfg_path = dest / "mcp_config.json"
    if mcp_cfg_path.is_file():
        raw_cfg = mcp_cfg_path.read_text(encoding="utf-8")
        cfg = json.loads(raw_cfg)
        uv_bin = shutil.which("uv") or "uv"
        for server_cfg in (cfg.get("mcpServers") or {}).values():
            if server_cfg.get("command") == "uv":
                server_cfg["command"] = uv_bin
            args = server_cfg.get("args") or []
            server_cfg["args"] = [
                arg.replace("${REPO_ROOT}", str(root)) if isinstance(arg, str) else arg
                for arg in args
            ]
        mcp_cfg_path.write_text(
            json.dumps(cfg, indent=2, ensure_ascii=False) + "\n",
            encoding="utf-8",
            newline="\n",
        )

    return dest
