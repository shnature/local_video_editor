# VALIDATION — Spec 012: Contraste oscuro en desplegables e inicio autónomo (`v0.12.281226`)

## Fecha
2026-12-28

## Criterios de finalización verificados
- [x] **RF-1 (Contraste oscuro en menús desplegables):** Aplicado `color-scheme: dark` en `:root`, `html`, `body` y `select`, mantenido en `bridge.ts` frente a cambios del host, y estilizados explícitamente `select`, `select option`, `select optgroup` y `select option:checked` con fondo oscuro (`#1f2430` / `#161922`) y texto blanco (`#f1f5f9`).
- [x] **RF-2 / RF-3 / RF-6 (Pantalla de inicio autónoma y ruta por defecto):** Expuesto `default_projects_dir` en `EditorStatePayload`, implementados `POST /api/project/create` y `POST /api/project/open` (y soporte MCP `create_project` / `open_project` en Side Pane), y pantalla `.startup-screen` para crear o abrir proyectos en un clic sin hablarle al agente.
- [x] **RF-4 (Selector nativo `.json`):** Añadidos modos `project` (abrir `.json`) y `project_save` (guardar nuevo `.json`) en `src/videdit/server/file_picker.py`.
- [x] **RF-5 / RF-7 (Botón «Proyecto» en topbar y manejo de errores):** Botón `Proyecto` para crear o cambiar a otro proyecto en cualquier momento (pausando y reiniciando el reproductor) y validación clara de rutas/JSON inválidos.
- [x] **Versionado:** Actualizado a `0.12.281226` en `pyproject.toml`, `src/videdit/__init__.py`, `ui/package.json` y `ui/src/bridge.ts`.

## Resultados de pruebas
- **Build UI (`npm --prefix ui run build`):** `tsc --noEmit && vite build` → `src/videdit/ui_dist/index.html` (`547.84 kB`, 0 errores TS).
- **Tests Node (`node --test --experimental-strip-types ui/src/*.test.ts`):** **22 passed, 0 failed** (incluyendo 3 nuevos en `project_startup.test.ts`).
- **Tests Python (`uv run --no-sync pytest`):** **49 passed, 0 failed** en `25.01s` (incluyendo 3 nuevos en `tests/test_phase12_startup_and_projects.py`).
