# MEMORY.md — Editor de Video Local (Antigravity)
Memoria del proyecto entre sesiones. Máximo ~50 líneas: resume o elimina lo que ya no aporte.

## Estado actual
- **Fase 1 completada y validada** (`specs/001_fase1_nucleo_y_render_basico/`): modelo `project.json` (Pydantic v2), `ffprobe`, editor de clips, compilador/renderer FFmpeg (`cover`/`fit`/`blur_bg`, 16:9 y 9:16) y CLI `videdit`.
- Repositorio GitHub `local_video_editor` inicializado con `README.md` bilingüe (ES/EN) y licencia `The Unlicense`.
- Suite de pruebas: `uv run pytest -v` → **13 passed, 0 warnings** (incluyendo renders reales 16:9 y 9:16).
- Entorno: `uv 0.13.12` (`.venv` Python 3.12.12), `Gyan.FFmpeg 9.1` (`ffmpeg`/`ffprobe`).

## Decisiones (y por qué)
- **Enfoque AI-First (`project.json` + Servidor MCP + Skill):** permite que Google Antigravity edite directamente de forma determinista y no destructiva, sin automatización frágil de GUI.
- **Stack ligero y local (Python 3.11+ + FFmpeg/FFprobe):** evita Electron y dependencias pesadas; FFmpeg cubre todo el procesado multimedia local.
- **Textos y subtítulos vía formato ASS + filtro `ass` de FFmpeg:** más limpio, estilizable (YouTube 16:9 / Reels 9:16) y fiable en Windows que encadenar filtros `drawtext`.
- **UI híbrida ligera (MCP App en Side Pane + web `localhost`):** permite previsualizar y ajustar cortes/textos manualmente sincronizado con el agente.
- **Alcance MVP acotado:** solo importar media, cortar/dividir/reordenar clips, transiciones simples, textos, subtítulos y exportar 16:9 / 9:16.
- **Spec-Driven Development ligero:** cada fase de `DESIGN.md` sigue `spec.md` (plantilla `SpecDrivenDev_/spec_plantilla.md`) → `PLAN.md` → Implementación → Validación, guardado en `specs/<Nombre_spec>/`.
- **Entorno y rutas (Fase 1):** gestión con `uv`; `ffmpeg`/`ffprobe` instalados en sistema (con fallback env/WinGet); rutas de media relativas dentro del proyecto y absolutas fuera.
- **Git y versionado:** una rama por spec, merge a `main` solo tras validar, commits siempre con aprobación previa; versión `0.<n>.<DDMMAA>` (Fase 1 = `0.1.261226`).

## Aprendizajes y errores a evitar
- En Windows, tras instalar `Gyan.FFmpeg` con `winget`, las sesiones abiertas pueden no tener aún recargado el `PATH`; `binaries.py` incluye fallback automático a `%LOCALAPPDATA%\Microsoft\WinGet\Links` y `Packages`.

## Próximos pasos
- Iniciar **Fase 2** (`specs/002_fase2_transiciones_textos_subtitulos/spec.md`): transiciones `xfade`/`acrossfade`, pista `audio_track`, generador `.ass`, `.srt`, zonas seguras Reels y extracción de frames de verificación.
