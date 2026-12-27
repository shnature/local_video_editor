# MEMORY.md — Editor de Video Local (Antigravity)
Memoria del proyecto entre sesiones. Máximo ~50 líneas: resume o elimina lo que ya no aporte.

## Estado actual
- **Fases 1–5 (`v0.1`–`v0.5.261226`), fix ASR (`f3988d9`) y Spec 006 (`v0.6.261226`) en `main`:** 36 tests Python + UI compilada.
- **Spec 007 (`v0.7.261226`) implementada y validada** en rama `spec/007-fix-ui-sidepane-stage-visibility`: corregido desbordamiento CSS Grid del timeline que desplazaba `.stage` (video y subtítulos) fuera del Side Pane, layout responsive `<= 760px` con inspector desplegable, `video_sync.ts` sin destrucción de `<video>` en Play/Pausa y cabecera `CORP: cross-origin` (`6` tests Node + `36` tests Python + verificación real en Chromium headless en verde).
- Entorno: `uv 0.13.12` (`.venv` Python 3.12.12), `Gyan.FFmpeg 9.1`, `Node v26.15.0` / `npm 11.21.3`.

## Decisiones (y por qué)
- **Enfoque AI-First (`project.json` + Servidor MCP + Skill):** permite que Google Antigravity edite directamente de forma determinista y no destructiva, sin automatización frágil de GUI.
- **Stack ligero y local (Python 3.11+ + FFmpeg/FFprobe):** evita Electron y dependencias pesadas; FFmpeg cubre todo el procesado multimedia local.
- **Textos y subtítulos vía formato ASS + filtro `ass` de FFmpeg:** más limpio, estilizable (YouTube 16:9 / Reels 9:16) y fiable en Windows que encadenar filtros `drawtext`.
- **UI híbrida ligera (MCP App en Side Pane + web `localhost`):** permite previsualizar y ajustar cortes/textos manualmente sincronizado con el agente.
- **Spec-Driven Development en todo desarrollo:** cualquier funcionalidad, mejora o corrección de errores sigue `spec.md` → `PLAN.md` → Implementación → Validación en `specs/<Nombre_spec>/`, en su propia rama y con versión `0.<n>.<DDMMAA>`.
- **Git y versionado:** una rama por spec, merge a `main` solo tras validar, commits con aprobación previa + `git push` automático tras cada commit aprobado; versión `0.<n>.<DDMMAA>`.
- **Fuentes y transiciones:** `Segoe UI` por defecto + catálogo Windows y carpeta `fonts/` (`fontsdir`); transiciones inválidas al editar clips se limpian automáticamente con aviso.

## Aprendizajes y errores a evitar
- En Windows, usar fallback WinGet en `binaries.py`; si `videdit-mcp.exe` está activo en Antigravity, usar `uv run --no-sync` para evitar `os error 32`.
- Para `xfade` usar `settb=AVTB`; en `ass=filename='...'` en Windows escapar `:` como `\:` sobre ruta POSIX.
- En `mcp 2.x`, usar `MCPServer` (`mcp.server.mcpserver`) y `.structured_content`.
- `faster-whisper 1.2.1` + `av 19.1.0` falla en `metadata_errors`; `transcribe.py` lee WAV 16 kHz PCM16 directo con `wave` + `numpy`.
- En CSS Grid con timeline ancho (`trackWidth`), declarar siempre `grid-template-columns: minmax(0, 1fr)` en `.layout` y `min-width: 0` en sus hijos, o el grid expande `.workspace`/`.stage-wrap` y empuja `.stage` fuera del Side Pane.

## Próximos pasos
- Confirmar funcionamiento de Spec 007 en el Side Pane de Antigravity y, tras aprobación del usuario, mergear `spec/007-fix-ui-sidepane-stage-visibility` a `main` con tag `v0.7.261226`.
