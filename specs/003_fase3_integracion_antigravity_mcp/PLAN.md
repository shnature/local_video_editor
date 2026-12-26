# PLAN — Spec 003 (Fase 3: Integración Nativa con Google Antigravity — MCP, Undo/Redo y Plugin)

Plan técnico detallado para implementar y validar **RF-1** a **RF-14** de `specs/003_fase3_integracion_antigravity_mcp/spec.md` en la rama `spec/003-fase3-integracion-antigravity-mcp` (versión `0.3.261226`).

---

## 1. Archivos a crear y modificar

### Nuevos archivos
- `src/videdit/core/history.py` — `ProjectHistory` (pilas `undo`/`redo` con límite configurable de 50 snapshots JSON) y `ProjectSession` (gestión de proyecto activo, carga/guardado atómico, `apply_mutation`, `undo`, `redo`, cambio limpio de proyecto).
- `src/videdit/mcp_server/__init__.py`
- `src/videdit/mcp_server/jobs.py` — `RenderJobManager` ligero (hilos `threading.Thread` para `render_video(background=True)` y consulta thread-safe con `get_render_status(job_id)`).
- `src/videdit/mcp_server/server.py` — Servidor `FastMCP("local-video-editor")` (transporte `stdio`) con el catálogo completo de herramientas MCP, helpers de respuesta estructurada y captura controlada de `VidEditError`.
- `src/videdit/mcp_server/plugin_installer.py` — Lógica de `install_antigravity_plugin(target_dir=None, repo_root=None)` para instalar/actualizar el bundle en `~/.gemini/config/plugins/local-video-editor` resolviendo la ruta real del proyecto en `mcp_config.json`.
- `antigravity-plugin/plugin.json` — Manifiesto del plugin (`name: "local-video-editor"`, descripción, logo, `suggestedPrompts`).
- `antigravity-plugin/mcp_config.json` — Configuración `mcpServers` apuntando a `uv --directory <repo> run videdit-mcp`.
- `antigravity-plugin/assets/logo.svg` — Icono vectorial ligero propio.
- `antigravity-plugin/skills/video-editor/SKILL.md` — Guía completa para Google Antigravity (YouTube 16:9 vs Reels 9:16, zonas seguras, subtítulos, fuentes `Segoe UI`, `undo`/`redo` y autoverificación visual obligatoria con `render_preview_frame` + `read_file`).
- `tests/test_history.py` — Pruebas unitarias de `ProjectHistory` y `ProjectSession` (`undo`, `redo`, límite 50, limpieza de `redo_stack`, cambio de proyecto).
- `tests/test_mcp_server.py` — Pruebas unitarias e integración real del servidor MCP: listado de herramientas MCP, flujo completo de edición + `undo`/`redo` + `render_preview_frame` + `render_video` (síncrono y `background=True` + `get_render_status`), manejo de errores y validación de `antigravity-plugin/` + `install-plugin`.

### Archivos modificados
- `pyproject.toml`, `src/videdit/__init__.py` — Actualizar versión a `0.3.261226`, añadir dependencia `mcp>=1.2` y entry point `videdit-mcp = "videdit.mcp_server.server:main"`.
- `src/videdit/cli.py` — Añadir subcomandos `videdit mcp` (lanza el servidor MCP stdio) y `videdit install-plugin [--target <dir>]`.

---

## 2. Detalle técnico por componente

### 2.1 Historial y Sesión (`src/videdit/core/history.py`)
- `ProjectHistory(max_steps: int = 50)`:
  - Guarda snapshots inmutables (`project.model_dump_json()`) en `undo_stack: list[str]` y `redo_stack: list[str]`.
  - `push(project)`: añade snapshot al final, recorta por delante si excede `max_steps` y limpia `redo_stack`.
  - `undo(current_project) -> Project`: si `undo_stack` está vacío lanza `ProjectError("No hay cambios para deshacer.")`; guarda el actual en `redo_stack` y restaura el último de `undo_stack`.
  - `redo(current_project) -> Project`: si `redo_stack` está vacío lanza `ProjectError("No hay cambios para rehacer.")`; guarda el actual en `undo_stack` y restaura el último de `redo_stack`.
  - `clear()`, `can_undo`, `can_redo`, `undo_count`, `redo_count`.
- `ProjectSession`:
  - Mantiene `project_path: Path | None`, `project: Project | None` y `history: ProjectHistory`.
  - `create(project_path, preset, name, fps)`: crea proyecto, limpia historial y fija sesión activa.
  - `open(project_path)`: carga `project.json`, limpia historial si cambia de ruta (o recarga limpio) y fija sesión activa.
  - `resolve(project_path: str | None) -> tuple[Path, Project]`: si `project_path` es `None`, usa el proyecto activo (o lanza `ProjectError` claro en español); si se pasa una ruta distinta a la activa, la abre reiniciando historial.
  - `mutate(project_path, fn) -> tuple[T, list[str]]`: resuelve proyecto, guarda snapshot previo en `history`, ejecuta `fn(project, path, warnings)`; si falla, restaura snapshot previo sin corromper sesión ni disco; si tiene éxito, guarda atómicamente con `save_project`.

### 2.2 Jobs de render en segundo plano (`src/videdit/mcp_server/jobs.py`)
- `RenderJob` (dataclass): `job_id`, `status` (`"running" | "completed" | "failed"`), `output_path`, `error`, `duration`, `width`, `height`, `fps`, `started_at`, `finished_at`.
- `RenderJobManager`:
  - Protegido con `threading.Lock`.
  - `submit(project_snapshot: Project, project_path: Path, output_path: Path, quality: RenderQuality) -> RenderJob`: clona el `Project` (para que ediciones concurrentes no afecten el render en curso), lanza hilo `daemon=True` ejecutando `render_project` y actualiza estado a `completed` o `failed`.
  - `get(job_id: str) -> RenderJob` (lanza `RenderError` si `job_id` no existe).

### 2.3 Servidor MCP (`src/videdit/mcp_server/server.py`)
- Usa `from mcp.server.fastmcp import FastMCP` (sin escribir nunca en `stdout`; logs solo a `stderr`).
- Helper `_ok(**payload)` y `_err(exc)` que devuelven diccionarios JSON consistentes:
  - Éxito: `{"ok": True, ..., "warnings": [...], "can_undo": bool, "can_redo": bool, "summary": {...}}`.
  - Error: `{"ok": False, "error": str(exc)}`.
- **Catálogo de herramientas MCP (34 tools):**
  - Proyecto/sesión (7): `create_project`, `open_project`, `get_project_summary`, `set_project_preset`, `undo`, `redo`, `list_fonts`.
  - Media (3): `inspect_media`, `import_media`, `list_media`.
  - Clips (6): `add_clip`, `trim_clip`, `split_clip`, `move_clip`, `update_clip`, `remove_clip`.
  - Transiciones (2): `set_transition`, `remove_transition`.
  - Audio auxiliar (4): `add_audio_clip`, `update_audio_clip`, `remove_audio_clip`, `list_audio_clips`.
  - Textos (4): `add_text`, `update_text`, `remove_text`, `list_texts`.
  - Subtítulos (7): `import_srt`, `export_srt`, `set_subtitles`, `add_subtitle`, `update_subtitle`, `remove_subtitle`, `set_subtitle_style`, `list_subtitles` (8 tools -> 35 total).
  - Preview y Render (3): `render_preview_frame`, `render_video`, `get_render_status`.
- Punto de entrada `main()` ejecutando `mcp.run(transport="stdio")`.

### 2.4 Plugin de Antigravity (`antigravity-plugin/` + `plugin_installer.py`)
- `antigravity-plugin/plugin.json`:
  - `name`: `"local-video-editor"`
  - `description`: descripción clara en español (y keywords YouTube, Reels, FFmpeg, subtítulos).
  - `logo`: `"assets/logo.svg"`
  - `suggestedPrompts`: 3 prompts útiles en español (montar Reel 9:16, montar video YouTube 16:9 con subtítulos SRT, revisar encuadre/textos con previews).
- `antigravity-plugin/mcp_config.json`:
  - Plantilla con servidor `"videdit"` usando `"command": "uv"`, `"args": ["--directory", "${REPO_ROOT}", "run", "videdit-mcp"]`.
  - Al ejecutar `videdit install-plugin`, sustituye `${REPO_ROOT}` por la ruta absoluta real del repositorio (y también resuelve el ejecutable `uv` si hace falta) al copiar a `%USERPROFILE%\.gemini\config\plugins\local-video-editor\`.
- `antigravity-plugin/skills/video-editor/SKILL.md`:
  - Frontmatter estándar (`name: video-editor`, `description: ...`).
  - Flujo recomendado paso a paso, tabla de presets 16:9 vs 9:16, reglas de zonas seguras y longitud de subtítulos, fuentes (`Segoe UI` + `list_fonts`), uso de `undo`/`redo` y verificación visual obligatoria (`render_preview_frame` → `read_file`).

---

## 3. Plan de implementación y validación

1. **Paso 1:** Actualizar `pyproject.toml` (`0.3.261226`, `mcp>=1.2`, script `videdit-mcp`), `src/videdit/__init__.py` y ejecutar `uv sync`.
2. **Paso 2:** Implementar `src/videdit/core/history.py` y `tests/test_history.py`.
3. **Paso 3:** Implementar `src/videdit/mcp_server/jobs.py`, `src/videdit/mcp_server/server.py` y `src/videdit/mcp_server/plugin_installer.py`.
4. **Paso 4:** Crear el bundle `antigravity-plugin/` (`plugin.json`, `mcp_config.json`, `assets/logo.svg`, `skills/video-editor/SKILL.md`) y añadir `videdit mcp` y `videdit install-plugin` en `src/videdit/cli.py`.
5. **Paso 5:** Escribir `tests/test_mcp_server.py` (incluyendo verificación del servidor FastMCP real, flujo completo con `undo`/`redo`, `render_preview_frame`, `render_video` síncrono y `background=True`, validación del bundle y `install-plugin`).
6. **Paso 6:** Ejecutar `uv run pytest -v` (0 warnings), probar arranque real de `uv run videdit-mcp` (comprobando que no ensucia `stdout`), ejecutar `uv run videdit install-plugin` en `%USERPROFILE%\.gemini\config\plugins\local-video-editor\`, comprobar la presencia en inventario de plugins de Antigravity, redactar `VALIDATION.md` y actualizar `MEMORY.md` y `DEV_LOG.md`.
7. **Paso 7:** Solicitar aprobación para commit + push en `spec/003-fase3-integracion-antigravity-mcp` y posterior merge + tag `v0.3.261226` en `main`.
