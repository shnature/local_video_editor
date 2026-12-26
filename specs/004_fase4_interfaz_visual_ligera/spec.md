# Spec 004 — Fase 4: Interfaz Visual Ligera (Timeline + Reproductor + MCP App)

## Contexto y objetivo
Dotar al editor local (`v0.3.261226`) de una **interfaz visual ligera, rápida y sin Electron** que permita al usuario ver el video con overlays en tiempo real, navegar por una línea de tiempo simple de 4 carriles, ajustar cortes/transiciones/textos/subtítulos y exportar el `.mp4` final, tanto desde un **navegador local (`http://127.0.0.1:<puerto>`)** como embebida directamente en el **Side Pane de Google Antigravity (MCP App `ui://`)** sincronizada en vivo con las ediciones que realice el agente. Esta spec corresponde a la versión `0.4.<DDMMAA>` en la rama `spec/004-fase4-interfaz-visual-ligera`.

## Usuarios / actores
- **Usuario personal (creador):** previsualiza el montaje, revisa encuadres y zonas seguras de Reels, ajusta cortes/propiedades visualmente y exporta el video.
- **Google Antigravity (agente IA):** abre el editor en el Side Pane mediante `open_editor_ui` y sus ediciones vía herramientas MCP se reflejan automáticamente en la interfaz abierta.

## Historias de usuario
- **H1:** Como usuario, quiero abrir mi proyecto con `videdit ui proyecto.json` en el navegador local para reproducir los clips con textos y subtítulos superpuestos en vivo sin esperar un render completo por cada cambio.
- **H2:** Como usuario, quiero que Antigravity pueda abrir la misma interfaz visual directamente en el Side Pane (`open_editor_ui`) y ver al instante los cambios que hace el agente o ajustar yo mismo un corte o texto.
- **H3:** Como usuario, quiero activar una guía visual de **zonas seguras** en formato Instagram Reels (9:16) para confirmar de un vistazo que títulos y subtítulos no se solapan con los botones de Instagram.
- **H4:** Como usuario, quiero seleccionar cualquier clip, audio, texto o subtítulo en la línea de tiempo de 4 carriles, editar sus propiedades básicas, deshacer/rehacer y pulsar **Exportar MP4** viendo el progreso/estado del render.

## Requisitos funcionales (criterios de aceptación en EARS)

### 1. Servidor local de medios, API y sincronización (`src/videdit/server/`)
- **RF-1:** CUANDO se inicie el servidor local (`videdit ui <proyecto.json>` o automáticamente al abrir la MCP App), EL SISTEMA levantará un servidor HTTP/WebSocket con **FastAPI + Uvicorn** enlazado exclusivamente a `127.0.0.1` (puerto configurable o libre automáticamente) cargando el proyecto de forma no destructiva.
- **RF-2:** CUANDO la UI solicite un recurso multimedia (`GET /api/media/{media_id}`), EL SISTEMA servirá el archivo original desde disco con soporte estándar de cabeceras HTTP `Range` (`206 Partial Content`, `Accept-Ranges: bytes`) para permitir *scrubbing* instantáneo sin copiar ni modificar el archivo.
- **RF-3:** CUANDO la UI solicite la miniatura de un recurso (`GET /api/thumbnails/{media_id}`), EL SISTEMA generará una imagen JPEG ligera bajo demanda con `ffmpeg` (cacheada para evitar regeneraciones repetidas).
- **RF-4:** EL SISTEMA expondrá endpoints REST locales conectados directamente al núcleo existente (`ProjectSession` + `editor.py` + `RenderJobManager`) para consultar el estado completo del proyecto (`GET /api/project`), cambiar preset, `undo`/`redo`, editar clips (`add`/`trim`/`split`/`move`/`update`/`remove`), transiciones (`set`/`remove`), `audio_track`, `text_track`, `subtitles` y lanzar/consultar renders (`POST /api/render`, `GET /api/render/{job_id}`).
- **RF-5:** MIENTRAS la UI esté conectada por WebSocket (`WS /ws`), EL SISTEMA notificará un evento `project_updated` tanto tras cada edición desde la API como cuando `project.json` cambie externamente en disco (p. ej. desde Antigravity vía MCP o desde la CLI), manteniendo la vista sincronizada en tiempo real.
- **RF-6:** SI una petición REST intenta acceder a un `media_id` fuera del proyecto o realiza una operación inválida, ENTONCES EL SISTEMA devolverá un código HTTP adecuado (`400`/`404`) con un mensaje de error claro en español sin exponer rutas arbitrarias del sistema de archivos.

### 2. Interfaz visual ligera (`ui/` — TypeScript + Vite single-file)
- **RF-7:** EL SISTEMA compilará el frontend (`ui/`) en un **único archivo HTML autocontenido** (`vite-plugin-singlefile`, `< 2 MiB`) servible tanto por FastAPI (`GET /`) como por el recurso MCP App `ui://videdit/editor.html`.
- **RF-8:** EL SISTEMA mostrará en español una interfaz minimalista compuesta por:
  - **Barra superior:** nombre del proyecto, selector de preset (`YouTube 16:9` / `Reels 9:16`), botones `Deshacer` / `Rehacer`, selector de **Zonas seguras**, y botón **Exportar MP4** (calidad `draft`/`standard`/`high` + estado del job).
  - **Reproductor con overlay en vivo:** lienzo proporcionado al preset (16:9 o 9:16) que reproduce los clips de `video_track` (video e imágenes) sincronizados con el cabezal (*playhead*) respetando `fit_mode` (`cover`/`fit`/`blur_bg`), superpone en tiempo real `text_track` y `subtitles` (`youtube_classic` / `reels_bold`) y dibuja opcionalmente las **guías de zonas seguras** de Instagram Reels (superior ≥ 12%, inferior ≥ 22%, derecha ≥ 14%).
  - **Línea de tiempo simplificada (4 carriles):** carriles de **Video** (con miniaturas, indicadores de transición, botones de dividir en el cabezal y mover), **Audio**, **Textos** y **Subtítulos**, con regla temporal clicable/arrastrable, controles Play/Pausa y zoom horizontal.
  - **Panel de propiedades contextual:** muestra y permite editar en vivo los campos del elemento seleccionado (clip, transición, audio, texto o subtítulo) y añadir nuevos textos o subtítulos rápidamente.
- **RF-9:** MIENTRAS la UI funcione en modo **MCP App** dentro de Antigravity, EL SISTEMA usará `@modelcontextprotocol/ext-apps` (`App`, `applyDocumentTheme`, `applyHostStyleVariables`) para adaptarse al tema claro/oscuro del host, persistir cada edición inmediatamente vía `app.callServerTool(...)` y conectar con el servidor local de medios para reproducir los archivos locales.

### 3. Integración MCP App en el servidor MCP y CLI
- **RF-10:** EL SISTEMA registrará en `src/videdit/mcp_server/server.py` el recurso `ui://videdit/editor.html` (`mime_type="text/html;profile=mcp-app"`) con política `_meta.ui.csp` habilitando únicamente el origen local (`http://127.0.0.1:*` / `ws://127.0.0.1:*` del servidor de medios) y `prefersBorder: False`.
- **RF-11:** EL SISTEMA añadirá la herramienta MCP `open_editor_ui(project_path: str | None = None)` vinculada a `ui://videdit/editor.html` con `entrypoints` de Antigravity (`aux_pane` con `hideFloatingComposer: true` y `global`), que asegure que el servidor local de medios está activo y devuelva el estado inicial del proyecto y la URL local del servidor de medios en `structuredContent` (funcionando también cuando se invoca con `{}`).
- **RF-12:** EL SISTEMA añadirá una herramienta de solo-app (`visibility: ["app"]`) o estado estructurado (`get_editor_state`) para que la MCP App recupere el estado completo del proyecto sin superar el límite de 1 MiB en la trayectoria.
- **RF-13:** EL SISTEMA añadirá el subcomando CLI `videdit ui <proyecto.json> [--host 127.0.0.1] [--port 8765] [--no-open]` y actualizará el plugin (`videdit install-plugin`) y `SKILL.md` para documentar `open_editor_ui`.

## Requisitos no funcionales
- **Seguridad local:** El servidor HTTP/WS debe enlazar por defecto a `127.0.0.1` y solo servir archivos registrados explícitamente en `project.media` (nunca rutas arbitrarias del disco).
- **Ligereza:** Bundle HTML único `< 2 MiB` (muy por debajo del límite de 10 MiB de MCP Apps); sin Electron ni frameworks pesados.
- **Idioma:** Toda la interfaz de usuario, tooltips y errores visibles en español.
- **Edición no destructiva:** Ninguna acción de la UI ni del servidor de streaming alterará archivos de media originales.
- **Versionado:** Actualizar `pyproject.toml` y `src/videdit/__init__.py` a `0.4.<DDMMAA>`.

## Casos límite
- Proyecto vacío (0 clips) abierto en la UI o mediante `open_editor_ui({})` sin proyecto activo → mostrar pantalla limpia de estado vacío indicando cómo crear/abrir un proyecto sin errores JS.
- Archivo de media faltante en disco al solicitar streaming o miniatura → devolver `404` limpio sin romper el servidor.
- Solicitudes `Range` parciales, abiertas (`bytes=0-`) o fuera de rango (`416 Range Not Satisfiable`).
- Edición simultánea desde Antigravity (MCP) mientras la UI web está abierta → el watcher de `project.json` detecta el cambio de `mtime`/contenido y envía `project_updated` por WebSocket.
- Puerto por defecto ocupado al arrancar desde `open_editor_ui` → seleccionar automáticamente un puerto libre en `127.0.0.1`.
- Tema claro/oscuro en Antigravity (`onhostcontextchanged`) → la UI actualiza sus variables CSS en caliente.

## Fuera de alcance
- Transcripción automática local (`faster-whisper`) o detección automática de silencios (Fase 5).
- Edición avanzada de curvas de audio, formas de onda en alta resolución por WebAudio o renderizado en cliente con WebCodecs/WASM.
- Acceso remoto por red o autenticación multiusuario (uso estrictamente personal y local en `127.0.0.1`).

## Criterios de finalización
1. Build del frontend (`npm run build` en `ui/`) exitoso generando un único archivo HTML autocontenido y empaquetado en `src/videdit/ui_dist/index.html`.
2. Toda la suite Python (`uv run pytest -v`) en verde con 0 warnings, incluyendo nuevas pruebas de:
   - API REST FastAPI, streaming HTTP `Range` (`206` y `416`), miniaturas, WebSocket y sincronización al modificar `project.json` en disco.
   - Registro del recurso `ui://videdit/editor.html` y herramienta `open_editor_ui` (incluyendo llamada con `{}`) en el servidor MCP.
3. Verificación visual y funcional real de la UI abriéndola en navegador local (`http://127.0.0.1:...`) sobre un proyecto real con clips, transición, texto y subtítulos (comprobando reproductor, overlays, zonas seguras, timeline de 4 carriles, edición de propiedades y consola sin errores).
4. Reinstalación del plugin actualizado (`uv run videdit install-plugin`), registro en `specs/004_fase4_interfaz_visual_ligera/VALIDATION.md`, actualización de `MEMORY.md`, `DEV_LOG.md`, versión `0.4.<DDMMAA>` y aprobación del usuario antes de commits y merge a `main`.

## Dudas abiertas
*(Todas resueltas el 2026-12-26)*
- **Dependencias nuevas para Fase 4:** Resuelto — aprobadas `fastapi>=0.115` y `websockets>=14.0` (`httpx` en `dev`) en Python, y `typescript`, `vite`, `vite-plugin-singlefile` y `@modelcontextprotocol/ext-apps` en `ui/`.
- **Estética base de la interfaz:** Resuelto — diseño oscuro minimalista tipo editor de video moderno con adaptación automática a las variables de tema claro/oscuro de Antigravity en el Side Pane.
