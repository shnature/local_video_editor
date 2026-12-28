# PLAN — Spec 012: Contraste oscuro en desplegables e inicio autónomo de proyectos

## 1. Backend: selector de archivos `.json` y endpoints de creación/apertura de proyecto
- **`src/videdit/server/file_picker.py`:**
  - Añadir filtro `"project"` en `_TK_FILTERS` y `_PS_FILTERS` (`"Proyectos videdit (*.json)"`) para abrir un `project.json` existente.
  - Añadir soporte de diálogo de guardado `"project_save"` (`filedialog.asksaveasfilename` en `tkinter` con `defaultextension=".json"`, `initialfile="project.json"` y `SaveFileDialog` en el respaldo PowerShell de Windows) para elegir dónde guardar un nuevo `project.json`.
- **`src/videdit/server/app.py`:**
  - Añadir `default_projects_dir: str(Path.home() / "videdit_projects")` en `build_editor_state_payload(session)` (tanto cuando `has_project` es `False` como cuando es `True`).
  - Añadir esquemas `CreateProjectPayload(project_path: str, preset: ProjectPreset = YOUTUBE_1080P, name: str | None = None, fps: int = 30)` y `OpenProjectPayload(project_path: str)`.
  - Añadir endpoints REST:
    - `POST /api/project/create`: ejecuta `session.create(Path(body.project_path), preset=body.preset, name=body.name, fps=body.fps)` y devuelve `await _notify_change()`.
    - `POST /api/project/open`: ejecuta `session.open(Path(body.project_path))` y devuelve `await _notify_change()`.
  - Ambos devuelven HTTP 400 con mensaje claro en español si ocurre `VidEditError` o si `project_path` está vacío.

## 2. Lógica pura de rutas de proyecto (`ui/src/project_startup.ts` + `ui/src/project_startup.test.ts`)
- Crear módulo puro `ui/src/project_startup.ts` (testeable en Node sin DOM):
  - `sanitizeProjectFolderName(name: string): string`: convierte un nombre legible (p. ej. `"Mi Reel #1"`) en un nombre de carpeta seguro (`"mi_reel_1"`, fallback `"mi_video"`).
  - `buildDefaultProjectPath(defaultDir: string | undefined, projectName: string): string`: combina `defaultDir` + carpeta saneada + `project.json` detectando el separador de plataforma (`\` en Windows si `defaultDir` contiene `\` o unidad `C:`, `/` en POSIX).
  - `validateProjectPathInput(path: string): string | null`: valida que la ruta no esté vacía y termine en `.json` (devolviendo mensaje en español si falta o es inválida).
- Crear `ui/src/project_startup.test.ts` probando rutas Windows/POSIX, saneamiento de caracteres especiales/acentos y validaciones.

## 3. Contraste oscuro garantizado en desplegables (`ui/src/styles.css` y `ui/src/bridge.ts`)
- **`ui/src/styles.css`:**
  - Declarar `color-scheme: dark;` en `:root`, `html`, `body` y `select`.
  - Definir tokens oscuros dedicados para controles desplegables (`--select-bg: #1f2430`, `--select-fg: #f1f5f9`, `--select-option-bg: #161922`, `--select-option-checked: #0284c7`) que no se inviertan con temas claros del host.
  - Aplicar explícitamente estilos en `select`, `select:focus`, `select option`, `select optgroup`, `select option:checked` y `select option:hover` garantizando fondo oscuro y texto blanco legible en todas las opciones.
  - Añadir estilos para la pantalla de inicio (`.startup-screen`, `.startup-card`, `.startup-grid`, `.startup-section`) adaptados tanto al Side Pane estrecho como a ventana completa.
- **`ui/src/bridge.ts`:**
  - Actualizar versión de `App` a `0.12.281226`.
  - Mantener `document.documentElement.style.colorScheme = "dark"` para que el host de Antigravity no fuerce `color-scheme: light` sobre los desplegables nativos.
  - Añadir métodos `createProject(payload)` y `openProject(projectPath)`:
    - En modo MCP App (`isMcpApp`): invocan las herramientas MCP `create_project` / `open_project` (actualizando la sesión del servidor MCP y refrescando estado vía `get_editor_state`).
    - En modo navegador local: invocan `POST /api/project/create` / `POST /api/project/open`.
- **`ui/src/types.ts`:**
  - Añadir campo opcional `default_projects_dir?: string` a `EditorStatePayload`.

## 4. Pantalla de inicio y modal «Proyecto» en la UI (`ui/src/main.ts`)
- **Helper `resetEditorPlaybackAndSelection()`:** pausa reproducción si estaba activa (`cancelAnimationFrame`), limpia `audioPool.clear()`, reinicia `playhead = 0`, `selection = { kind: "none" }`, `inspectorTab = "props"` y `activeJob = null`.
- **Componente reutilizable `renderProjectLauncherBody(mode: "startup" | "modal")`:**
  - **Sección 1 — Crear nuevo proyecto:**
    - Input `Nombre del proyecto` (por defecto `"mi_video"`), que actualiza automáticamente la ruta sugerida mientras el usuario no la haya editado manualmente.
    - Selectores de `Formato` (`youtube_1080p` / `instagram_reels`) y `FPS` (`30` / `60`).
    - Input `Archivo del proyecto (.json)` pre-rellenado con `buildDefaultProjectPath(state.default_projects_dir, name)` + botón `📁 Elegir ubicación…` (`pickLocalFile("project_save")`).
    - Botón primario `Crear proyecto`.
  - **Sección 2 — Abrir proyecto existente:**
    - Input de ruta `.json` + botón `📁 Examinar (.json)…` (`pickLocalFile("project")`).
    - Botón `Abrir proyecto`.
- **Pantalla vacía (`!state.has_project`):** renderiza `.startup-screen` con `renderProjectLauncherBody("startup")` para inicializar la app con un clic sin hablarle al agente.
- **Barra superior (con proyecto abierto):** añadir botón `Proyecto` que abre el modal `projectModalOpen` con `renderProjectLauncherBody("modal")` para crear o cambiar a otro proyecto en cualquier momento.

## 5. Versionado, compilación y pruebas
- Actualizar versión a `0.12.281226` en `pyproject.toml`, `src/videdit/__init__.py`, `ui/package.json` y `ui/src/bridge.ts`.
- Crear `tests/test_phase12_startup_and_projects.py` cubriendo:
  - `GET /api/project` sin proyecto abierto devuelve `has_project: false` y `default_projects_dir`.
  - `POST /api/project/create` crea carpetas padre + `project.json` válido y activa el proyecto en sesión.
  - `POST /api/project/open` abre otro `project.json` existente y rechaza con 400 rutas inexistentes o JSON corrupto.
  - `POST /api/system/pick-file` con `kind="project"` y `kind="project_save"`.
- Ejecutar `npm --prefix ui run build`, `node --test --experimental-strip-types ui/src/*.test.ts` y `uv run --no-sync pytest`.
- Registrar validación en `specs/012_dark_dropdowns_and_ui_startup/VALIDATION.md`, `DEV_LOG.md` y `MEMORY.md`.
