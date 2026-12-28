# DEV_LOG.md — Registro Detallado de Cambios

Registro cronológico y detallado de todos los cambios realizados a nivel de código en el proyecto **Editor de Video Local (Antigravity)**.

## Formato de cada entrada
- **Fecha y Fase/Tarea**
- **Archivos creados / modificados / eliminados**
- **Resumen técnico de cambios** (clases, funciones, esquemas, comandos, dependencias)
- **Pruebas y verificación** (comandos ejecutados y resultado)

---

## 2026-12-26 — Inicialización de documentación

### Archivos creados
- `DESIGN.md` — Documento de diseño de arquitectura, componentes, stack y hoja de ruta (Fases 1–5).
- `MEMORY.md` — Memoria resumida del proyecto entre sesiones.
- `DEV_LOG.md` — Inicialización del registro técnico de cambios.
- `AGENTS.md` — Reglas del proyecto, stack, puntos críticos (Windows/FFmpeg/xfade/safe zones), límites y protocolo de actualización de `MEMORY.md` y `DEV_LOG.md`.

### Cambios de código
- Ninguno por el momento (repositorio en fase de diseño, previo a la Fase 1).

### Verificación
- N/A

---

## 2026-12-26 — Incorporación de flujo Spec-Driven Development

### Archivos modificados
- `AGENTS.md` — Añadida sección de flujo SDD (`spec.md` → `PLAN.md` → Implementación → Validación) usando `SpecDrivenDev_/spec_plantilla.md`, carpeta `specs/<Nombre_spec>/` en estructura y regla correspondiente en `Límites`.
- `MEMORY.md` — Registrada la decisión de usar SDD ligero por fases.

### Cambios de código
- Ninguno (actualización de reglas y flujo de trabajo).

### Verificación
- N/A

---

## 2026-12-26 — Fase 1: Especificación inicial (`spec.md`)

### Archivos creados / modificados
- Creado `specs/001_fase1_nucleo_y_render_basico/spec.md` — Especificación completa de la Fase 1 (Núcleo y Render Básico) siguiendo `SpecDrivenDev_/spec_plantilla.md`, con RF-1 a RF-19 en formato EARS, casos límite, fuera de alcance, criterios de finalización y 3 dudas abiertas bloqueantes.
- Actualizado `MEMORY.md` — Registrado estado de la Spec 001 y detección de entorno (Python 3.14.3; `ffmpeg`/`ffprobe` no encontrados en `PATH`).

### Cambios de código
- Ninguno (etapa de especificación SDD).

### Verificación
- Comprobación de entorno local: `python --version` → `Python 3.14.3`; `ffmpeg` y `ffprobe` no encontrados en `PATH`.

---

## 2026-12-26 — Fase 1: Cierre de `spec.md`, creación de `PLAN.md` e instalación de FFmpeg

### Archivos creados / modificados
- Modificado `specs/001_fase1_nucleo_y_render_basico/spec.md` — Cerradas las 3 dudas abiertas (`Gyan.FFmpeg` en sistema, rutas relativas dentro del proyecto / absolutas fuera en RF-6, entorno `uv`).
- Creado `specs/001_fase1_nucleo_y_render_basico/PLAN.md` — Plan técnico detallado de módulos, esquemas Pydantic, grafo `filter_complex` de FFmpeg, subcomandos CLI y suite de pruebas unitarias/integración.
- Actualizado `MEMORY.md` — Estado de Fase 1 y decisiones de entorno/rutas.

### Cambios de código
- Ninguno aún (etapa de planificación SDD + instalación de FFmpeg vía `winget`).

### Verificación
- `uv --version` → `uv 0.13.12`; `winget --version` → `v1.29.380`.
- Instalado `Gyan.FFmpeg` 9.1 vía `winget` (alias `ffmpeg`, `ffprobe`, `ffplay` registrados).

---

## 2026-12-26 — Fase 1: Implementación y validación completa (Spec 001)

### Archivos creados
- `pyproject.toml`, `.gitignore` — Configuración de proyecto Python con `uv`, `pydantic>=2.0`, `pytest>=8.0` y entry point `videdit`.
- `src/videdit/__init__.py`, `src/videdit/exceptions.py` — Jerarquía de excepciones de dominio en español (`VidEditError`, `ProjectError`, `MediaError`, `TimelineError`, `RenderError`, `BinaryNotFoundError`).
- `src/videdit/models/presets.py`, `src/videdit/models/project.py` — Presets (`youtube_1080p`, `instagram_reels`), `FitMode`, `RenderQuality`, `MediaType` y modelos Pydantic v2 (`Project`, `ProjectSettings`, `MediaAsset`, `VideoClip`, `SubtitlesConfig`).
- `src/videdit/core/storage.py` — Carga, guardado atómico (`os.replace`) y rutas relativas dentro del proyecto / absolutas fuera.
- `src/videdit/core/timeline.py`, `src/videdit/core/editor.py` — Cálculo de timeline y operaciones `create_project`, `set_project_preset`, `import_media`, `add_clip`, `trim_clip`, `split_clip`, `move_clip`, `remove_clip`, `update_clip`, `get_project_summary`.
- `src/videdit/media/binaries.py`, `src/videdit/media/probe.py` — Resolución de `ffmpeg`/`ffprobe` (env, PATH, fallback WinGet) e inspección JSON de metadatos y rotación.
- `src/videdit/media/compiler.py`, `src/videdit/media/renderer.py` — Compilador de grafo `filter_complex` (`cover`, `fit`, `blur_bg`, normalización `setsar=1`/`fps`/`yuv420p`, audio 48kHz estéreo + silencio sintético `anullsrc` para clips mudos/imágenes) y ejecución segura sin `shell=True`.
- `src/videdit/cli.py` — CLI `videdit` en español (`init`, `preset`, `inspect`, `media`, `clip`, `summary`, `render`).
- `tests/test_models.py`, `tests/test_editor.py`, `tests/test_compiler.py`, `tests/test_integration_render.py`, `tests/test_cli.py` — Suite completa de pruebas unitarias e integración multimedia real.
- `specs/001_fase1_nucleo_y_render_basico/VALIDATION.md` — Registro de validación de Spec 001.

### Verificación
- `uv sync` completado sin errores.
- `uv run pytest -v` → **13 passed, 0 warnings** (renders reales verificados con `ffprobe` en 16:9 y 9:16).
- `uv run videdit --help` verificado.

---

## 2026-12-26 — Inicialización de repositorio GitHub (`local_video_editor`)

### Archivos creados
- `README.md` — Documentación bilingüe (español e inglés) del proyecto, instalación, uso CLI y hoja de ruta.
- `LICENSE` — Licencia **The Unlicense** (dominio público, la más permisiva).

### Cambios de código
- Inicialización de Git (`main`), primer commit y publicación del repositorio `local_video_editor` en GitHub vía `gh`.

### Verificación
- Repositorio publicado en https://github.com/shnature/local_video_editor (`main`, commit `fb26a17`).

---

## 2026-12-26 — Reglas de ramas, commits con aprobación y versionado `0.n.DDMMAA`

### Archivos modificados
- `AGENTS.md` — Añadida sección `Git, ramas y versionado` (rama por spec, merge a `main` tras validación, commits solo con aprobación previa, formato `0.<n>.<DDMMAA>`) y reglas correspondientes en `Límites`.
- `pyproject.toml`, `src/videdit/__init__.py` — Actualizada versión de Fase 1 a `0.1.261226`.
- `MEMORY.md` — Registrada regla de Git y versionado.

### Verificación
- Pendiente aprobación del usuario para hacer commit y tag `v0.1.261226` en `main`.

---

## 2026-12-26 — Fase 2: Rama `spec/002-fase2-transiciones-textos-subtitulos` y `spec.md`

### Archivos creados / modificados
- Creado `specs/002_fase2_transiciones_textos_subtitulos/spec.md` — Especificación de la Fase 2 (RF-1 a RF-20): transiciones `xfade`/`acrossfade`, fades, pista `audio_track`, textos con zonas seguras, subtítulos `.srt`/`.ass`, `render_preview_frame` y CLI ampliada.
- Actualizado `MEMORY.md` — Estado de rama y Fase 2 en curso.

### Cambios de código
- Ninguno aún (etapa de especificación SDD en nueva rama; commit pendiente de aprobación).

### Verificación
- Rama `spec/002-fase2-transiciones-textos-subtitulos` creada desde `main` (`887fee4`).

---

## 2026-12-26 — Fase 2: Cierre de `spec.md` y creación de `PLAN.md`

### Archivos creados / modificados
- Modificado `specs/002_fase2_transiciones_textos_subtitulos/spec.md` — Cerradas las 2 dudas abiertas (`Segoe UI` + catálogo/carpeta `fonts/` en RF-9; limpieza automática de transiciones inválidas con aviso en RF-4).
- Creado `specs/002_fase2_transiciones_textos_subtitulos/PLAN.md` — Plan técnico detallado de modelos, `.srt`, `fonts.py`, `ass_generator.py`, `xfade`/`acrossfade`/`amix`, `render_preview_frame`, CLI y pruebas (versión `0.2.261226`).
- Actualizado `MEMORY.md` — Estado y decisiones de Fase 2.

### Cambios de código
- Ninguno aún (etapa de planificación SDD; commit pendiente de aprobación).

### Verificación
- N/A

---

## 2026-12-26 — Fase 2: Implementación y validación completa (Spec 002, `v0.2.261226`)

### Archivos creados
- `src/videdit/core/srt.py` — Parser y serializador `.srt` (BOM UTF-8, CRLF/LF, validación de rangos).
- `src/videdit/media/fonts.py` — Descubrimiento de fuentes Windows (`Segoe UI` por defecto) y carpeta opcional `fonts/` (`fontsdir`).
- `src/videdit/media/ass_generator.py` — Generador `.ass` con estilos `youtube_classic` y `reels_bold`, zonas seguras 9:16, colores `#RRGGBB[AA]` → `&HAABBGGRR` y escapado de rutas Windows para FFmpeg.
- `src/videdit/media/preview.py` — Extracción de fotogramas de verificación (`render_preview_frame`).
- `tests/test_phase2_core.py`, `tests/test_ass_and_compiler_p2.py`, `tests/test_integration_phase2.py` — Pruebas unitarias y de integración multimedia de Fase 2.
- `specs/002_fase2_transiciones_textos_subtitulos/VALIDATION.md` — Registro de validación de Spec 002.

### Archivos modificados
- `pyproject.toml`, `src/videdit/__init__.py` — Versión actualizada a `0.2.261226`.
- `src/videdit/models/presets.py`, `src/videdit/models/project.py`, `src/videdit/models/__init__.py` — Nuevos modelos `Transition`, `AudioClip`, `TextStyle`, `TextOverlay`, `SubtitleItem`, `fade_in`/`fade_out` retrocompatibles con Fase 1.
- `src/videdit/core/timeline.py`, `src/videdit/core/editor.py` — Cálculo de timeline con solapamientos `xfade`, limpieza automática `sanitize_transitions` con avisos, y CRUD de transiciones, `audio_track`, `text_track` y `subtitles`.
- `src/videdit/media/compiler.py`, `src/videdit/media/renderer.py` — Grafo `xfade`/`acrossfade` con `settb=AVTB`, mezcla `amix` de `audio_track`, filtro `ass` con limpieza automática de temporales.
- `src/videdit/cli.py` — Nuevos subcomandos `transition`, `audio`, `text`, `subtitle`, `fonts`, `preview` y avisos al editar clips.
- `tests/test_compiler.py` — Actualizada aserción de etiqueta intermedia `[vbase][abase]`.

### Verificación
- `uv run pytest -v` → **25 passed in 9.28s, 0 warnings**.
- Verificación visual completada sobre fotogramas PNG reales generados con `render_preview_frame` en 16:9 (`youtube_classic`) y 9:16 (`reels_bold` + zonas seguras).
- Pendiente aprobación del usuario para comitear en rama, mergear a `main` y etiquetar `v0.2.261226`.
- Actualizado `AGENTS.md` para ejecutar `git push` a `origin` tras cada commit aprobado; commit y push realizados en la rama `spec/002-fase2-transiciones-textos-subtitulos` (sin merge a `main` aún).

---

## 2026-12-26 — Fase 3: Rama `spec/003-fase3-integracion-antigravity-mcp` y `spec.md`

### Archivos creados / modificados
- Creado `specs/003_fase3_integracion_antigravity_mcp/spec.md` — Especificación de la Fase 3 (RF-1 a RF-14): historial `undo`/`redo`, servidor MCP (`FastMCP`, transporte `stdio`, 31 herramientas + render en segundo plano), bundle `antigravity-plugin/` (`plugin.json`, `mcp_config.json`, `SKILL.md`, `logo.svg`) y comando `videdit install-plugin`.
- Actualizado `MEMORY.md` — Estado tras merge de Fase 2 (`v0.2.261226`) e inicio de Fase 3.

### Cambios de código
- Ninguno aún (etapa de especificación SDD; commit pendiente de aprobación).

### Verificación
- Rama `spec/003-fase3-integracion-antigravity-mcp` creada desde `main` (`725b963`).

---

## 2026-12-26 — Fase 3: Cierre de `spec.md` y creación de `PLAN.md`

### Archivos creados / modificados
- Modificado `specs/003_fase3_integracion_antigravity_mcp/spec.md` — Cerradas las 2 dudas abiertas (`mcp>=1.2` aprobado e instalación local en `~/.gemini/config/plugins/local-video-editor/`).
- Creado `specs/003_fase3_integracion_antigravity_mcp/PLAN.md` — Plan técnico detallado de `history.py`, `mcp_server/` (`FastMCP`, `RenderJobManager`, `plugin_installer.py`), bundle `antigravity-plugin/`, CLI (`mcp`, `install-plugin`) y pruebas (`v0.3.261226`).
- Actualizado `MEMORY.md` — Estado de Fase 3 lista para implementar.

### Cambios de código
- Ninguno aún (etapa de planificación SDD; commit pendiente de aprobación).

### Verificación
- N/A

---

## 2026-12-26 — Fase 3: Implementación y validación completa (Spec 003, `v0.3.261226`)

### Archivos creados
- `src/videdit/core/history.py` — `ProjectHistory` (pilas `undo`/`redo` con límite 50 snapshots JSON) y `ProjectSession` (gestión de proyecto activo, mutaciones con rollback y guardado atómico).
- `src/videdit/mcp_server/jobs.py` — `RenderJobManager` con hilos daemon para `render_video(background=True)` y consulta `get_render_status`.
- `src/videdit/mcp_server/server.py` — Servidor MCP (`MCPServer` de `mcp 2.4.1`, transporte `stdio`) con 37 herramientas tipadas cubriendo todo el editor.
- `src/videdit/mcp_server/plugin_installer.py` — Instalador idempotente `install_antigravity_plugin` en `~/.gemini/config/plugins/local-video-editor`.
- `antigravity-plugin/plugin.json`, `antigravity-plugin/mcp_config.json`, `antigravity-plugin/assets/logo.svg`, `antigravity-plugin/skills/video-editor/SKILL.md` — Bundle completo del plugin para Google Antigravity.
- `tests/test_history.py`, `tests/test_mcp_server.py` — Pruebas unitarias e integración real del servidor MCP, `undo`/`redo`, renders síncrono/asíncrono y plugin.
- `specs/003_fase3_integracion_antigravity_mcp/VALIDATION.md` — Registro de validación de Spec 003.

### Archivos modificados
- `pyproject.toml`, `src/videdit/__init__.py` — Versión `0.3.261226`, dependencia `mcp>=1.2` y entry point `videdit-mcp`.
- `src/videdit/cli.py` — Nuevos subcomandos `videdit mcp` y `videdit install-plugin`.

### Verificación
- `uv sync` → `mcp 2.4.1` instalado correctamente.
- `uv run pytest -v` → **30 passed in 11.70s, 0 warnings**.
- `uv run videdit install-plugin` → instalado en `C:\Users\victo\.gemini\config\plugins\local-video-editor`.
- Pendiente aprobación del usuario para comitear/pushear en rama y mergear a `main`.

---

## 2026-12-26 — Fase 4: Rama `spec/004-fase4-interfaz-visual-ligera` y `spec.md`

### Archivos creados / modificados
- Creado `specs/004_fase4_interfaz_visual_ligera/spec.md` — Especificación de la Fase 4 (RF-1 a RF-13): servidor FastAPI/Uvicorn local con streaming `Range` y WebSocket, interfaz ligera single-file (reproductor con overlays y zonas seguras + timeline 4 carriles + inspector), recurso MCP App `ui://videdit/editor.html` + `open_editor_ui` y CLI `videdit ui`.
- Actualizado `MEMORY.md` — Estado tras merge de Fase 3 (`v0.3.261226`) e inicio de Fase 4 (Node `v26.15.0` y npm `11.21.3` verificados).

### Cambios de código
- Ninguno aún (etapa de especificación SDD; commit pendiente de aprobación).

### Verificación
- Rama `spec/004-fase4-interfaz-visual-ligera` creada desde `main` (`bb39fce`).
- Comprobado `node --version` (`v26.15.0`) y `npm --version` (`11.21.3`).

---

## 2026-12-26 — Fase 4: Cierre de `spec.md` y creación de `PLAN.md`

### Archivos creados / modificados
- Modificado `specs/004_fase4_interfaz_visual_ligera/spec.md` — Cerradas las 2 dudas abiertas (`fastapi`/`websockets` + `vite`/`@modelcontextprotocol/ext-apps` aprobadas; tema oscuro minimalista con adaptación al host).
- Creado `specs/004_fase4_interfaz_visual_ligera/PLAN.md` — Plan técnico detallado de `server/` (FastAPI, streaming `Range`, miniaturas, WebSocket), frontend `ui/` single-file, integración MCP App (`ui://videdit/editor.html`, `open_editor_ui`), CLI `videdit ui` y pruebas (`v0.4.261226`).
- Actualizado `MEMORY.md` — Estado de Fase 4 lista para implementar.

### Cambios de código
- Ninguno aún (etapa de planificación SDD; commit pendiente de aprobación).

### Verificación
- N/A

---

## 2026-12-26 — Fase 4: Implementación y validación completa (Spec 004, `v0.4.261226`)

### Archivos creados
- `src/videdit/server/__init__.py`, `thumbnails.py`, `streaming.py`, `app.py`, `runner.py` — Servidor FastAPI local (`127.0.0.1`), streaming HTTP `Range` (`200`/`206`/`416`), miniaturas JPEG cacheadas, API REST completa, WebSocket `/ws` con watcher de `project.json`, `LocalMediaServer` y `run_ui_server`.
- `ui/` (`package.json`, `tsconfig.json`, `vite.config.ts`, `index.html`, `src/types.ts`, `src/bridge.ts`, `src/styles.css`, `src/main.ts`) — Frontend ligero TypeScript + Vite (`vite-plugin-singlefile` + `@modelcontextprotocol/ext-apps`) compilado en `src/videdit/ui_dist/index.html` (`492.30 kB`).
- `tests/test_server_and_ui.py` — Pruebas de FastAPI, streaming `Range`, miniaturas, WebSocket y MCP App (`ui://videdit/editor.html`, `open_editor_ui`, `get_editor_state`).
- `specs/004_fase4_interfaz_visual_ligera/VALIDATION.md` — Registro de validación de Spec 004.

### Archivos modificados
- `pyproject.toml`, `src/videdit/__init__.py`, `.gitignore` — Versión `0.4.261226`, dependencias `fastapi>=0.115`, `websockets>=14.0`, `httpx>=0.27` (dev) e ignorado de `ui/node_modules/` y `ui/dist/`.
- `src/videdit/mcp_server/server.py` — Añadido recurso `ui://videdit/editor.html`, herramienta `open_editor_ui` (`aux_pane` + `global`) y `get_editor_state` (`visibility: ["app"]`).
- `src/videdit/cli.py`, `antigravity-plugin/skills/video-editor/SKILL.md` — Añadido subcomando `videdit ui` y documentación de `open_editor_ui`.

### Verificación
- `cd ui && npm run build` → compilado `src/videdit/ui_dist/index.html` (`492.30 kB`, 0 errores TS).
- `.venv\Scripts\pytest.exe -v` → **32 passed in 12.57s, 0 warnings**.
- `.venv\Scripts\python.exe -m videdit.cli install-plugin` → plugin actualizado localmente.
- Pendiente aprobación del usuario para comitear/pushear en rama y mergear a `main`.

---

## 2026-12-26 — Fase 5: Rama `spec/005-fase5-autosubtitulos-silencios-plantillas` y `spec.md`

### Archivos creados / modificados
- Creado `specs/005_fase5_autosubtitulos_silencios_plantillas/spec.md` — Especificación de la Fase 5 (RF-1 a RF-12): detección/corte automático de silencios (`silencedetect`), auto-subtítulos locales (`faster-whisper` con ajuste de líneas 16:9/9:16), plantillas de estilo reutilizables, herramientas MCP, CLI y actualización de `README.md`.
- Actualizado `MEMORY.md` — Estado tras merge de Fase 4 (`v0.4.261226`), aprendizaje de `uv run --no-sync` en Windows e inicio de Fase 5.

### Cambios de código
- Ninguno aún (etapa de especificación SDD; commit pendiente de aprobación).

### Verificación
- Rama `spec/005-fase5-autosubtitulos-silencios-plantillas` creada desde `main` (`a8cc888`).

---

## 2026-12-26 — Fase 5: Cierre de `spec.md` y creación de `PLAN.md`

### Archivos creados / modificados
- Modificado `specs/005_fase5_autosubtitulos_silencios_plantillas/spec.md` — Cerradas las 2 dudas abiertas (`faster-whisper>=1.1` como extra `asr` instalado en `.venv`; plantillas globales en `~/.videdit/templates.json`).
- Creado `specs/005_fase5_autosubtitulos_silencios_plantillas/PLAN.md` — Plan técnico detallado de `silence.py`, `transcribe.py`, `templates.py`, 7 herramientas MCP, CLI, `--no-sync` en `mcp_config.json`, `SKILL.md` y `README.md` (`v0.5.261226`).
- Actualizado `MEMORY.md` — Estado de Fase 5 lista para implementar.

### Cambios de código
- Ninguno aún (etapa de planificación SDD; commit pendiente de aprobación).

### Verificación
- N/A

---

## 2026-12-26 — Fase 5: Implementación y validación completa (Spec 005, `v0.5.261226`)

### Archivos creados
- `src/videdit/media/silence.py` — Detección de silencios vía FFmpeg `silencedetect`, inversión a segmentos hablados y fusión con `padding`.
- `src/videdit/media/transcribe.py` — Extracción WAV 16 kHz mono (sobre `media_id` o timeline compuesto usando `nullsink`), transcripción local con `faster-whisper 1.2.1` y segmentación automática de líneas (42 car. en 16:9 / 22 car. en 9:16).
- `src/videdit/core/templates.py` — Plantillas de estilo globales `StyleTemplate` en `~/.videdit/templates.json` con guardado atómico.
- `tests/test_phase5_features.py` — Pruebas de silencios reales con FFmpeg, auto-subtítulos, plantillas globales y herramientas MCP/CLI.
- `specs/005_fase5_autosubtitulos_silencios_plantillas/VALIDATION.md` — Registro de validación de Spec 005.

### Archivos modificados
- `pyproject.toml`, `src/videdit/__init__.py` — Versión `0.5.261226` y extra opcional `asr = ["faster-whisper>=1.1"]`.
- `src/videdit/core/editor.py` — Añadido `remove_clip_silences` con saneamiento automático de transiciones.
- `src/videdit/mcp_server/server.py`, `src/videdit/cli.py` — Añadidas 7 herramientas MCP (`detect_silences`, `remove_clip_silences`, `auto_subtitles`, `save/list/apply/delete_style_template`) y subcomandos CLI (`silence`, `subtitle auto`, `template`).
- `antigravity-plugin/mcp_config.json`, `antigravity-plugin/skills/video-editor/SKILL.md`, `README.md` — Añadido `--no-sync` en `mcp_config.json`, actualizada `SKILL.md` y actualizado `README.md` bilingüe completo (Fases 1–5).

### Verificación
- `uv pip install "faster-whisper>=1.1"` → `faster-whisper 1.2.1` instalado.
- `.venv\Scripts\pytest.exe -v` → **36 passed in 13.88s, 0 warnings**.
- `.venv\Scripts\python.exe -m videdit.cli install-plugin` → plugin actualizado localmente.
- Pendiente aprobación del usuario para comitear/pushear en rama y mergear a `main`.

---

## 2026-12-26 — Documentación exhaustiva de uso en `README.md`

### Archivos modificados
- `README.md` — Reescrito con guía completa de uso bilingüe (ES/EN) cubriendo los 3 modos de operación (Google Antigravity MCP + Side Pane en simultáneo, UI web local `videdit ui` y referencia completa de CLI `videdit`), eliminando referencias a fases de desarrollo.

### Verificación
- Pendiente aprobación del usuario para comitear y subir a `origin/main`.

---

## 2026-12-26 — Fix en `auto_subtitles` (`faster-whisper` + `PyAV 19.1.0`)

### Archivos modificados
- `src/videdit/media/transcribe.py` — Añadido `_load_wav_float32` (`wave` + `numpy`) para pasar el audio 16 kHz mono directamente como array `float32` a `WhisperModel.transcribe(...)`, evitando el `TypeError: open() got an unexpected keyword argument 'metadata_errors'` entre `faster-whisper 1.2.1` y `av 19.1.0`, y envolviendo errores inesperados en `MediaError`.
- `MEMORY.md` — Registrado aprendizaje sobre `faster-whisper` + `av 19.1.0`.

### Verificación
- Prueba real de `transcribe_audio_file` con `faster-whisper` (`tiny`, `es`) sobre WAV sintético → `ASR_REAL_OK`.
- `.venv\Scripts\pytest.exe tests/test_phase5_features.py -v` → **4 passed in 2.23s**.
- Pendiente aprobación del usuario para comitear y pushear a `origin/main`.

---

## 2026-12-26 — SDD para todo desarrollo + Spec 006 (`spec/006-fix-ui-audio-track-playback`)

### Archivos creados / modificados
- Modificado `AGENTS.md` y `MEMORY.md` — Clarificado que **todo desarrollo** (funcionalidades, mejoras y correcciones de errores, no solo las fases iniciales de `DESIGN.md`) sigue el flujo SDD (`spec.md` → `PLAN.md` → Implementación → Validación) en su propia rama y con versionado `0.<n>.<DDMMAA>`.
- Creado `specs/006_fix_ui_audio_track_playback/spec.md` — Especificación completa (RF-1 a RF-8) para corregir la reproducción y sincronización de `audio_track` en el reproductor de vista previa de la UI (`v0.6.<DDMMAA>`).

### Cambios de código
- Ninguno aún (etapa de especificación SDD en rama `spec/006-fix-ui-audio-track-playback`; commit pendiente de aprobación).

### Verificación
- Rama `spec/006-fix-ui-audio-track-playback` creada desde `main` (`f3988d9`).

---

## 2026-12-26 — Spec 006: Creación de `PLAN.md`

### Archivos creados / modificados
- Creado `specs/006_fix_ui_audio_track_playback/PLAN.md` — Plan técnico detallado de `ui/src/audio_sync.ts`, `ui/src/audio_sync.test.ts`, integración en `ui/src/main.ts`, recompilación single-file y pruebas Python/Node (`v0.6.261226`).
- Actualizado `MEMORY.md` — Estado de Spec 006 lista para implementar.

### Cambios de código
- Ninguno aún (etapa de planificación SDD; commit pendiente de aprobación).

### Verificación
- N/A

---

## 2026-12-26 — Spec 006: Implementación y validación completa (`v0.6.261226`)

### Archivos creados
- `ui/src/audio_sync.ts` — Lógica pura `computeAudioClipState` (`start_at`, `source_in`, `fade_in`/`fade_out`, clamp `[0.0, 1.0]`, `muted`) y gestor persistente `AudioTrackPool` fuera de `root.innerHTML`.
- `ui/src/audio_sync.test.ts` — Pruebas unitarias nativas de Node (`node --test`).
- `specs/006_fix_ui_audio_track_playback/VALIDATION.md` — Registro de validación de Spec 006.

### Archivos modificados
- `pyproject.toml`, `src/videdit/__init__.py`, `ui/package.json`, `ui/src/bridge.ts` — Versión `0.6.261226` y script `npm test`.
- `ui/tsconfig.json` — Habilitado `allowImportingTsExtensions` y excluido `src/**/*.test.ts` del build.
- `ui/src/main.ts` — Integrado `AudioTrackPool` en `syncStageMedia()`, `togglePlay()`, fin de reproducción y estado vacío; añadido control `Silenciado` (`muted`) en el inspector de Audio.
- `src/videdit/ui_dist/index.html` — Recompilado (`494.46 kB`).
- `tests/test_server_and_ui.py` — Añadida cobertura REST de `audio_track` (`POST /api/audio`, `PATCH /api/audio/{id}` con `muted`, `undo`/`redo`).

### Verificación
- `cd ui && npm test` → **3 passed, 0 failed**.
- `cd ui && npm run build` → compilado `src/videdit/ui_dist/index.html` (`494.46 kB`, 0 errores TS).
- `.venv\Scripts\pytest.exe -v` → **36 passed in 13.85s, 0 warnings**.
- `.venv\Scripts\python.exe -m videdit.cli install-plugin` → plugin actualizado localmente.
- Pendiente aprobación del usuario para comitear/pushear en rama y mergear a `main`.


---

## 2026-12-26 — Spec 007: Visibilidad del reproductor y layout responsive en el Side Pane (`v0.7.261226`)

### Archivos creados
- `specs/007_fix_ui_sidepane_stage_visibility/{spec.md,PLAN.md,VALIDATION.md}` — Documentación SDD completa del análisis de causa raíz, plan técnico y resultados de validación en Chromium headless.
- `ui/src/video_sync.ts` — Sincronización estable de `<video>` (`syncVideoElement`, `applyPendingVideoSeek` diferido hasta `loadedmetadata`, `formatVideoError` en español).
- `ui/src/video_sync.test.ts` — Pruebas unitarias en Node (`node --test`).

### Archivos modificados
- `ui/src/styles.css` — Contención estricta de CSS Grid/Flex (`grid-template-columns: minmax(0, 1fr)` en `.layout`, `min-width: 0` en contenedores), `.stage-bounds` con `container-type: size` (`cqw`/`cqh`) para 9:16 y 16:9 exactos, capas `z-index` explícitas (`overlay-layer: 3`, `safe-zones: 4`), `.media-error-banner` y layout responsive `<= 760px` con inspector desplegable.
- `ui/src/main.ts` — Integración de `syncVideoElement` sin reconstruir `root.innerHTML` en `togglePlay()` ni al terminar la reproducción, escucha de `loadedmetadata`/`loadeddata`/`error`, botón de alternancia **Inspector** en paneles estrechos y escalado legible de subtítulos/textos con `cqw`.
- `src/videdit/server/streaming.py`, `src/videdit/server/app.py` — Añadida cabecera `Cross-Origin-Resource-Policy: cross-origin` en medios y miniaturas.
- `src/videdit/ui_dist/index.html` — Recompilado (`499.34 kB`).
- `pyproject.toml`, `src/videdit/__init__.py`, `ui/package.json`, `ui/src/bridge.ts` — Versión `0.7.261226`.
- `tests/test_server_and_ui.py` — Verificación de cabecera `Cross-Origin-Resource-Policy: cross-origin` y reglas de contención/capas en `ui_dist/index.html`.
- `MEMORY.md` — Actualizado estado con Spec 007 y aprendizaje sobre contención CSS Grid (`minmax(0, 1fr)` + `min-width: 0`).

### Verificación
- `cd ui && npm test` → **6 passed, 0 failed**.
- `cd ui && npm run build` → compilado `src/videdit/ui_dist/index.html` (`499.34 kB`, 0 errores TS).
- `.venv\Scripts\pytest.exe -v` → **36 passed in 13.67s, 0 warnings**.
- Verificación real en Chromium headless (`380×750`, `480×750`, `600×750`, `1280×750`, 9:16 y 16:9, timeline de 40 s con `trackWidth = 3720 px`) → **8/8 OK**, capturas visuales `480×750` verificadas.
- `.venv\Scripts\python.exe -m videdit.cli install-plugin` → plugin actualizado localmente.


---

## 2026-12-26 — Spec 008: Carril independiente de Música (`loop`) y Pista de Imágenes superpuestas (`v0.8.261226`)

### Archivos creados
- `specs/008_music_track_and_images/{spec.md,PLAN.md,VALIDATION.md}` — Documentación SDD completa.
- `tests/test_phase8_music_and_images.py` — Pruebas de modelo, CRUD, retrocompatibilidad, MCP, REST, MIME `.webp`, render MP4 real con música en bucle e imagen PNG transparente y `render_preview_frame`.

### Archivos modificados
- `src/videdit/models/presets.py`, `src/videdit/models/project.py` — Añadidos `AudioTrackKind` (`audio`/`music`), `ImagePosition`, `AudioClip.track`, `AudioClip.loop`, `ImageOverlay` y `Project.image_track`.
- `src/videdit/core/editor.py` — Parámetros `track`/`loop` en `add/update_audio_clip`, CRUD `add/update/remove_image_overlay` y contadores en `get_project_summary`.
- `src/videdit/media/compiler.py` — Composición de `image_track` con `scale`, `format=rgba`, `colorchannelmixer` y `overlay` en zonas seguras antes de ASS; soporte de `AudioClip.loop` vía `aloop=loop=-1`.
- `src/videdit/server/streaming.py`, `src/videdit/server/app.py` — Fallback MIME `.webp`, endpoints REST `/api/images` y campos `track`/`loop` en `/api/audio`.
- `src/videdit/mcp_server/server.py`, `src/videdit/cli.py`, `antigravity-plugin/skills/video-editor/SKILL.md` — 4 herramientas MCP (`add/update/remove/list_image_overlays`), `track`/`loop` en `add/update_audio_clip` y subcomando CLI `videdit image`.
- `ui/src/{types.ts,audio_sync.ts,audio_sync.test.ts,bridge.ts,styles.css,main.ts}`, `src/videdit/ui_dist/index.html` — Timeline de 6 carriles (**Video**, **Audio**, **Música**, **Imágenes**, **Textos**, **Subtítulos**), soporte `loop` en `AudioTrackPool`, vista previa en vivo de `image_track` e inspector de Imágenes/Música (`505.37 kB`).
- `pyproject.toml`, `src/videdit/__init__.py`, `ui/package.json`, `MEMORY.md` — Versión `0.8.261226` y memoria actualizada.

### Verificación
- `cd ui && npm test` → **7 passed, 0 failed**.
- `cd ui && npm run build` → compilado `src/videdit/ui_dist/index.html` (`505.37 kB`, 0 errores TS).
- `.venv\Scripts\pytest.exe -v` → **39 passed in 18.97s, 0 warnings**.
- `.venv\Scripts\python.exe -m videdit.cli install-plugin` → plugin actualizado localmente.
- Pendiente aprobación del usuario para commit/push en rama y merge a `main`.


---

## 2026-12-28 — Spec 009: Edición manual en timeline, subtítulos y exportación (`v0.9.281226`)

### Archivos creados
- `specs/009_manual_editing_and_export/spec.md`, `PLAN.md`, `VALIDATION.md` — Documentación SDD completa de la Spec 009.
- `ui/src/timeline_drag.ts` — Lógica pura de arrastre y recorte (`computeDragResult`) para clips de video, audio, música (con soporte `loop=true`), imágenes, textos y subtítulos.
- `ui/src/timeline_drag.test.ts` — Pruebas unitarias en Node (`node --test`) cubriendo los límites y modos de arrastre.
- `tests/test_phase9_manual_editing_and_export.py` — Pruebas de integración REST para recorte de video/audio/subtítulos, estilo global con fuente, descarga/exportación `.srt` y descarga de MP4 renderizado.

### Archivos modificados
- `src/videdit/server/app.py` — Añadidos endpoints `GET /api/render/{job_id}/download`, `GET /api/subtitles/export.srt` y `POST /api/subtitles/export` (`ExportSrtPayload`).
- `ui/src/bridge.ts` — Añadidos `renderDownloadUrl`, `srtDownloadUrl`, `exportSrtFile` y versión `0.9.281226`.
- `ui/src/main.ts`, `ui/src/styles.css` — Añadidos tiradores de recorte y desplazamiento en timeline con badge flotante en vivo, campos `source_in`/`source_out` en inspector de Audio/Música, pestaña dedicada `Subtítulos (N)` con lista cronológica editable y selector de fuente global, y modal de exportación mejorado con resumen del proyecto, progreso, exportación opcional de `.srt` y botones de descarga directa MP4/SRT.
- `src/videdit/ui_dist/index.html` — Recompilado (`523.17 kB`).
- `pyproject.toml`, `src/videdit/__init__.py`, `ui/package.json` — Versión `0.9.281226`.
- `MEMORY.md` — Actualizado estado tras merge de Spec 008 y validación de Spec 009.

### Verificación
- `npm --prefix ui run build` → compilado `src/videdit/ui_dist/index.html` (`523.17 kB`, 0 errores TS).
- `node --test --experimental-strip-types ui/src/audio_sync.test.ts ui/src/timeline_drag.test.ts` → **10 passed, 0 failed**.
- `uv run --no-sync pytest` → **42 passed, 0 failed** (39 existentes + 3 nuevos en `test_phase9_manual_editing_and_export.py`).
- Pendiente aprobación del usuario para comitear/pushear en rama `spec/009-manual-editing-and-export` y mergear a `main`.


---

## 2026-12-28 — Spec 010: Previsualización de transiciones y fade in/out en el editor (`v0.10.281226`)

### Archivos creados
- `specs/010_preview_transitions_and_fades/spec.md`, `PLAN.md`, `VALIDATION.md` — Documentación SDD paso a paso de la Spec 010.
- `ui/src/stage_compose.ts` — Módulo puro `computeClipFadeFactor` y `computeStageComposition` para calcular opacidad, `transform`, `clipPath`, `zIndex` y `effectiveVolume` en doble capa por paridad (`clip.index % 2`).
- `ui/src/stage_compose.test.ts` — Pruebas unitarias en Node cubriendo `fade_in`/`fade_out`, `muted`, las 6 transiciones y limpieza de capa.

### Archivos modificados
- `AGENTS.md` — Añadida regla explícita de SDD paso a paso con preguntas al elaborar la spec y aprobación obligatoria antes de cada fase.
- `ui/src/main.ts`, `ui/src/styles.css` — Escenario de doble capa (`#stage-layer-0` y `#stage-layer-1`) con sincronización en vivo de transiciones y fades tanto en `Play` como en pausa (*scrubbing*).
- `src/videdit/ui_dist/index.html` — Recompilado (`526.79 kB`).
- `pyproject.toml`, `src/videdit/__init__.py`, `ui/package.json`, `ui/src/bridge.ts` — Versión `0.10.281226`.
- `MEMORY.md` — Actualizado estado tras merge de Spec 009 y validación de Spec 010.

### Verificación
- `npm --prefix ui run build` → `src/videdit/ui_dist/index.html` (`526.79 kB`, 0 errores TS).
- `node --test --experimental-strip-types ui/src/audio_sync.test.ts ui/src/timeline_drag.test.ts ui/src/stage_compose.test.ts` → **15 passed, 0 failed**.
- `uv run --no-sync pytest` → **42 passed, 0 failed** (17.04s).
- Pendiente aprobación del usuario para comitear/pushear en rama `spec/010-preview-transitions-and-fades` y mergear a `main`.


---

## 2026-12-28 — Spec 011: Importación manual de medios y subtítulos desde la interfaz (`v0.11.281226`)

### Archivos creados
- `specs/011_manual_media_import/spec.md`, `PLAN.md`, `VALIDATION.md` — Documentación SDD paso a paso de la Spec 011.
- `src/videdit/server/file_picker.py` — Selector nativo de archivos locales en subproceso aislado (`tkinter.filedialog` + respaldo PowerShell en Windows) con filtros en español y manejo de cancelación/entornos sin GUI.
- `ui/src/media_import.ts`, `ui/src/media_import.test.ts` — Lógica pura de filtros `accept`, validación de extensiones por pista, compatibilidad de biblioteca y opciones por defecto.
- `tests/test_phase11_manual_import.py` — Pruebas REST de importación por ruta, deduplicación, subida binaria sin `python-multipart`, importación `.srt` (reemplazar/añadir) y selector nativo.

### Archivos modificados
- `src/videdit/models/presets.py`, `src/videdit/server/streaming.py` — Añadido soporte para audio `.aac`, `.ogg` y `.flac`.
- `src/videdit/core/editor.py` — Extraído `import_srt_content(project, content, append)` reutilizado por `import_srt`.
- `src/videdit/server/app.py` — Añadidos endpoints `POST /api/system/pick-file`, `POST /api/media/import`, `POST /api/media/upload` y `POST /api/subtitles/import`.
- `ui/src/bridge.ts`, `ui/src/main.ts`, `ui/src/styles.css` — Botón `+ Importar` en topbar, botones `+` en carriles del timeline, modal unificado de importación y pestaña **Medios (N)** en el inspector.
- `src/videdit/ui_dist/index.html` — Recompilado (`540.35 kB`).
- `pyproject.toml`, `src/videdit/__init__.py`, `ui/package.json` — Versión `0.11.281226`.
- `MEMORY.md` — Actualizado estado tras merge de Spec 010 y validación de Spec 011.

### Verificación
- `npm --prefix ui run build` → `src/videdit/ui_dist/index.html` (`540.35 kB`, 0 errores TS).
- `node --test --experimental-strip-types ui/src/audio_sync.test.ts ui/src/timeline_drag.test.ts ui/src/stage_compose.test.ts ui/src/media_import.test.ts` → **19 passed, 0 failed**.
- `uv run --no-sync pytest` → **46 passed, 0 failed** (`18.19s`).
- Pendiente aprobación del usuario para comitear/pushear en rama `spec/011-manual-media-import` y mergear a `main`.


---

## 2026-12-28 — Spec 012: Contraste oscuro en desplegables e inicio autónomo de proyectos (`v0.12.281226`)

### Archivos creados
- `specs/012_dark_dropdowns_and_ui_startup/spec.md`, `PLAN.md`, `VALIDATION.md` — Documentación SDD paso a paso de la Spec 012.
- `ui/src/project_startup.ts`, `ui/src/project_startup.test.ts` — Utilidades puras para saneamiento de nombres de carpeta y construcción/validación de rutas `.json` en Windows y POSIX.
- `tests/test_phase12_startup_and_projects.py` — Pruebas REST de `default_projects_dir`, `POST /api/project/create`, `POST /api/project/open` y selector nativo `project` / `project_save`.

### Archivos modificados
- `src/videdit/server/file_picker.py` — Añadidos modos `project` y `project_save` (diálogo abrir/guardar `.json` en `tkinter` y respaldo PowerShell).
- `src/videdit/server/app.py` — Añadido `default_projects_dir` en `build_editor_state_payload` y nuevos endpoints `POST /api/project/create` y `POST /api/project/open`.
- `ui/src/styles.css`, `ui/src/bridge.ts`, `ui/src/types.ts`, `ui/src/main.ts` — Forzado `color-scheme: dark` y contraste oscuro explícito en `select`/`option`/`optgroup`, pantalla de inicio interactiva sin proyecto abierto y botón/modal **Proyecto** en la barra superior.
- `src/videdit/ui_dist/index.html` — Recompilado (`547.84 kB`).
- `pyproject.toml`, `src/videdit/__init__.py`, `ui/package.json` — Versión `0.12.281226`.
- `MEMORY.md` — Actualizado estado tras merge de Spec 011 y validación de Spec 012.

### Verificación
- `npm --prefix ui run build` → `src/videdit/ui_dist/index.html` (`547.84 kB`, 0 errores TS).
- `node --test --experimental-strip-types ui/src/audio_sync.test.ts ui/src/timeline_drag.test.ts ui/src/stage_compose.test.ts ui/src/media_import.test.ts ui/src/project_startup.test.ts` → **22 passed, 0 failed**.
- `uv run --no-sync pytest` → **49 passed, 0 failed** (`25.01s`).
- Pendiente aprobación del usuario para comitear/pushear en rama `spec/012-dark-dropdowns-and-ui-startup` y mergear a `main`.


---

## 2026-12-28 — Spec 013: Posición flexible de subtítulos (manual y vía agente MCP) (`v0.13.281226`)

### Archivos creados
- `specs/013_subtitle_position/spec.md`, `PLAN.md`, `VALIDATION.md` — Documentación SDD paso a paso de la Spec 013.
- `ui/src/subtitle_position.ts`, `ui/src/subtitle_position.test.ts` — Lógica pura para posicionar subtítulos en CSS y convertir/acotar `[0.05, 0.95]` coordenadas al arrastrar en el escenario.
- `tests/test_phase13_subtitle_position.py` — Pruebas de compatibilidad hacia atrás, validación, ASS para los 5 modos, REST, MCP y render real de fotogramas (`render_preview_frame`).

### Archivos modificados
- `src/videdit/models/project.py`, `src/videdit/core/editor.py`, `src/videdit/media/ass_generator.py` — Añadidos `position`, `x`, `y` en `SubtitlesConfig`, `set_subtitle_style` y generador ASS (`{\pos(px,py)}` en modo `custom`).
- `src/videdit/server/app.py`, `src/videdit/mcp_server/server.py`, `src/videdit/cli.py`, `antigravity-plugin/skills/video-editor/SKILL.md` — Expuestos `position`, `x`, `y` en REST, MCP, CLI y documentación del skill.
- `ui/src/types.ts`, `ui/src/bridge.ts`, `ui/src/styles.css`, `ui/src/main.ts` — Selector de posición + sliders `X% / Y%` en el inspector y arrastre directo de `.subtitle-overlay` sobre la vista previa del video.
- `src/videdit/ui_dist/index.html` — Recompilado (`553.20 kB`).
- `pyproject.toml`, `src/videdit/__init__.py`, `ui/package.json` — Versión `0.13.281226`.
- `MEMORY.md` — Actualizado estado tras merge de Spec 012 y validación de Spec 013.

### Verificación
- `npm --prefix ui run build` → `src/videdit/ui_dist/index.html` (`553.20 kB`, 0 errores TS).
- `node --test --experimental-strip-types ui/src/*.test.ts` → **25 passed, 0 failed**.
- `uv run --no-sync pytest` → **52 passed, 0 failed** (`19.32s`).
- Pendiente aprobación del usuario para comitear/pushear en rama `spec/013-subtitle-position` y mergear a `main`.
