# PLAN — Spec 004 (Fase 4: Interfaz Visual Ligera — Servidor HTTP/WS, UI Single-File y MCP App)

Plan técnico detallado para implementar y validar **RF-1** a **RF-13** de `specs/004_fase4_interfaz_visual_ligera/spec.md` en la rama `spec/004-fase4-interfaz-visual-ligera` (versión `0.4.261226`).

---

## 1. Archivos a crear y modificar

### Nuevos archivos (Backend y Streaming)
- `src/videdit/server/__init__.py`
- `src/videdit/server/thumbnails.py` — Generación bajo demanda y caché en disco temporal de miniaturas JPEG (`320px` ancho) con `ffmpeg` para clips de video e imágenes.
- `src/videdit/server/streaming.py` — Streaming HTTP con soporte estándar de cabeceras `Range` (`206 Partial Content`, `200 OK`, `416 Range Not Satisfiable`, `Accept-Ranges: bytes`) y detección MIME sin copiar archivos originales.
- `src/videdit/server/app.py` — Aplicación FastAPI (`create_web_app(session, job_manager, ui_html_path=None)`):
  - `GET /` — Sirve el HTML single-file compilado (`src/videdit/ui_dist/index.html`).
  - `GET /api/project` — Estado completo (`project`, `summary`, `can_undo`, `can_redo`, `fonts`, `project_path`).
  - `GET /api/media/{media_id}` — Streaming `Range` restringido estrictamente a `project.media`.
  - `GET /api/thumbnails/{media_id}` — Miniatura JPEG cacheada.
  - Endpoints REST de mutación (conectados a `ProjectSession` + notificación WebSocket `project_updated`):
    - `POST /api/project/preset`, `POST /api/undo`, `POST /api/redo`
    - `POST /api/clips`, `PATCH /api/clips/{clip_id}`, `POST /api/clips/{clip_id}/split`, `POST /api/clips/{clip_id}/move`, `DELETE /api/clips/{clip_id}`
    - `PUT /api/clips/{clip_id}/transition`, `DELETE /api/clips/{clip_id}/transition`
    - `POST /api/audio`, `PATCH /api/audio/{audio_id}`, `DELETE /api/audio/{audio_id}`
    - `POST /api/texts`, `PATCH /api/texts/{text_id}`, `DELETE /api/texts/{text_id}`
    - `POST /api/subtitles`, `PATCH /api/subtitles/{subtitle_id}`, `DELETE /api/subtitles/{subtitle_id}`, `PATCH /api/subtitles/style`
    - `POST /api/render`, `GET /api/render/{job_id}`
  - `WS /ws` — Hub WebSocket + tarea en segundo plano que vigila `mtime`/tamaño de `project.json` cada `0.5s` y emite `{"type": "project_updated"}` ante cambios externos (p. ej. Antigravity vía MCP o CLI).
- `src/videdit/server/runner.py` — Lanzador local de Uvicorn en `127.0.0.1` (`pick_free_port`, `LocalMediaServer` en hilo daemon para uso desde `open_editor_ui`, y `run_ui_server` para `videdit ui`).

### Nuevos archivos (Frontend ligero `ui/` → Single-File HTML)
- `ui/package.json`, `ui/tsconfig.json`, `ui/vite.config.ts`, `ui/index.html`
- `ui/src/types.ts` — Tipos TypeScript espejados de `project.json` y `summary`.
- `ui/src/bridge.ts` — Capa de transporte dual:
  - Modo **navegador local**: `fetch` REST + `WebSocket` (`/ws`) con reconexión automática.
  - Modo **MCP App (Antigravity Side Pane)**: `@modelcontextprotocol/ext-apps` (`App`, `applyDocumentTheme`, `applyHostStyleVariables`, `ontoolresult`, `app.callServerTool` para persistir cada edición inmediatamente) + URL local `mediaServerUrl` para streaming `<video>` y miniaturas.
- `ui/src/styles.css` — Tema oscuro minimalista tipo editor profesional (respetando variables CSS del host `--color-background-*`, `--color-text-*`, `--color-border-*`, `--font-sans` con fallbacks oscuros cuidados).
- `ui/src/main.ts` — UI completa en TypeScript vanilla modular (sin frameworks pesados):
  - **Barra superior:** nombre del proyecto, preset (`YouTube 16:9` / `Reels 9:16`), `Deshacer`/`Rehacer`, toggle **Zonas seguras**, modal/panel compacto de **Exportar MP4** (calidad + progreso/estado).
  - **Reproductor con overlay en vivo:** lienzo 16:9 / 9:16, `<video>` + `<img>` sincronizados con *playhead* y `fit_mode` (`cover`/`fit`/`blur_bg`), audio auxiliar sincronizado si existe, overlays en vivo de `text_track` y `subtitles` (`youtube_classic` / `reels_bold`) y capa SVG/CSS de **Zonas seguras Reels** (superior ≥ 12%, inferior ≥ 22%, derecha ≥ 14%).
  - **Línea de tiempo (4 carriles):** regla temporal clicable/arrastrable, botones Play/Pausa, zoom, dividir en el cabezal y 4 carriles (Video con miniaturas e iconos de transición, Audio, Textos y Subtítulos).
  - **Inspector contextual (panel derecho):** edición en vivo de Clip, Transición, Audio, Texto o Subtítulo seleccionado + botones rápidos `+ Texto` y `+ Subtítulo`.
- `src/videdit/ui_dist/index.html` — Artefacto compilado single-file generado por `npm run build` (empaquetado en la distribución Python).

### Nuevos archivos de pruebas
- `tests/test_server_and_ui.py` — Pruebas de FastAPI (`TestClient`): `GET /`, `GET /api/project`, streaming `Range` (`200`, `206`, `416`), `404` de seguridad/inexistentes, miniaturas JPEG reales, CRUD REST + `undo`/`redo`, `POST /api/render` + status, WebSocket + detección de cambio externo en `project.json`, y pruebas MCP App (`ui://videdit/editor.html` + `open_editor_ui({})` + `get_editor_state`).

### Archivos modificados
- `pyproject.toml`, `src/videdit/__init__.py` — Versión `0.4.261226`, añadir `fastapi>=0.115` y `websockets>=14.0` en `dependencies`, `httpx>=0.27` en `dev`, e incluir `src/videdit/ui_dist` en el build wheel.
- `.gitignore` — Ignorar `ui/node_modules/` y `ui/dist/`.
- `src/videdit/mcp_server/server.py` — Registrar recurso `ui://videdit/editor.html` (`mime_type="text/html;profile=mcp-app"`, `_meta.ui.csp` con el origen local del `LocalMediaServer` y `prefersBorder: False`), herramienta `open_editor_ui` (con `entrypoints` `aux_pane` + `global`, `hideFloatingComposer: true`, argumentos opcionales para lanzamiento `{}`) y herramienta app-only `get_editor_state`.
- `src/videdit/cli.py` — Añadir `videdit ui <proyecto.json> [--host 127.0.0.1] [--port 8765] [--no-open]`.
- `antigravity-plugin/skills/video-editor/SKILL.md` — Documentar `open_editor_ui` para abrir el editor visual en el Side Pane.

---

## 2. Detalles críticos de diseño

1. **Streaming `Range` en Windows:** abrir el archivo en binario, calcular `(start, end)` según `Range: bytes=A-B`, devolver `206 Partial Content` con `Content-Range`, `Content-Length`, `Accept-Ranges: bytes` y `CORS` permitido únicamente para orígenes locales/iframe MCP App (`Access-Control-Allow-Origin: *` solo en `GET /api/media/*` y `GET /api/thumbnails/*`, manteniendo `127.0.0.1` exclusivo).
2. **CSP de MCP App + servidor de medios local:** `LocalMediaServer` elige un puerto libre en `127.0.0.1` al inicializar el servidor MCP (o de forma perezosa), y el recurso `ui://videdit/editor.html` declara ese origen exacto (`http://127.0.0.1:<port>`, `ws://127.0.0.1:<port>`) en `_meta.ui.csp.resourceDomains` y `connectDomains` para que `<video>`, `<img>` y WebSocket funcionen dentro del iframe aislado de Antigravity.
3. **Resincronización sin conflictos:** cuando la UI web realiza una edición por REST, el watcher actualiza su `last_mtime` conocido para evitar doble refresco; cuando Antigravity (MCP) o la CLI modifican `project.json` en disco, el watcher recarga el archivo en sesión y emite `project_updated` a todos los clientes WebSocket conectados.

---

## 3. Plan de pasos de implementación y validación

1. **Paso 1:** Actualizar `pyproject.toml`, `src/videdit/__init__.py`, `.gitignore` y ejecutar `uv sync`.
2. **Paso 2:** Implementar `src/videdit/server/` (`thumbnails.py`, `streaming.py`, `app.py`, `runner.py`).
3. **Paso 3:** Crear y compilar el frontend ligero `ui/` (`npm install && npm run build` → `src/videdit/ui_dist/index.html`, verificando tamaño `< 2 MiB`).
4. **Paso 4:** Integrar MCP App (`ui://videdit/editor.html`, `open_editor_ui`, `get_editor_state`) en `mcp_server/server.py`, añadir `videdit ui` en `cli.py` y actualizar `antigravity-plugin/skills/video-editor/SKILL.md`.
5. **Paso 5:** Escribir y ejecutar `tests/test_server_and_ui.py` + toda la suite (`uv run pytest -v`, 0 warnings).
6. **Paso 6:** **Verificación visual real en navegador:** levantar `videdit ui` sobre un proyecto sintético completo (clips, transición, texto, subtítulos Reels 9:16), inspeccionar la interfaz viva en navegador local (confirmando reproductor, overlays, zonas seguras, timeline de 4 carriles, edición y 0 errores de consola), reinstalar plugin con `uv run videdit install-plugin`, redactar `VALIDATION.md` y actualizar `MEMORY.md` y `DEV_LOG.md`.
7. **Paso 7:** Pedir aprobación para commit + push en `spec/004-fase4-interfaz-visual-ligera` y posterior merge + tag `v0.4.261226` en `main`.
