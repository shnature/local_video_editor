# MEMORY.md — Editor de Video Local (Antigravity)
Memoria del proyecto entre sesiones. Máximo ~50 líneas: resume o elimina lo que ya no aporte.

## Estado actual
- **Fases 1–5 (`v0.1`–`v0.5.261226`) + fix ASR (`f3988d9`) en `main`:** 36 tests en verde.
- **Spec 006 (`v0.6.261226`) implementada y validada** en rama `spec/006-fix-ui-audio-track-playback` (3 tests Node + 36 tests Python en verde; `AudioTrackPool` sincronizado con `playhead`, fades y `muted` en UI `494 kB`); pendiente aprobación para commit/push y merge a `main`.
- Entorno: `uv 0.13.12` (`.venv` Python 3.12.12), `Gyan.FFmpeg 9.1`, `Node v26.15.0` / `npm 11.21.3`.

## Decisiones (y por qué)
- **Enfoque AI-First (`project.json` + Servidor MCP + Skill):** permite que Google Antigravity edite directamente de forma determinista y no destructiva, sin automatización frágil de GUI.
- **Stack ligero y local (Python 3.11+ + FFmpeg/FFprobe):** evita Electron y dependencias pesadas; FFmpeg cubre todo el procesado multimedia local.
- **Textos y subtítulos vía formato ASS + filtro `ass` de FFmpeg:** más limpio, estilizable (YouTube 16:9 / Reels 9:16) y fiable en Windows que encadenar filtros `drawtext`.
- **UI híbrida ligera (MCP App en Side Pane + web `localhost`):** permite previsualizar y ajustar cortes/textos manualmente sincronizado con el agente.
- **Alcance MVP acotado:** solo importar media, cortar/dividir/reordenar clips, transiciones simples, textos, subtítulos y exportar 16:9 / 9:16.
- **Spec-Driven Development en todo desarrollo:** cualquier funcionalidad, mejora o corrección de errores sigue `spec.md` → `PLAN.md` → Implementación → Validación en `specs/<Nombre_spec>/`, en su propia rama y con versión `0.<n>.<DDMMAA>`.
- **Entorno y rutas (Fase 1):** gestión con `uv`; `ffmpeg`/`ffprobe` instalados en sistema (con fallback env/WinGet); rutas de media relativas dentro del proyecto y absolutas fuera.
- **Git y versionado:** una rama por spec, merge a `main` solo tras validar, commits con aprobación previa + `git push` automático tras cada commit aprobado; versión `0.<n>.<DDMMAA>`.
- **Fuentes y transiciones (Fase 2):** `Segoe UI` por defecto + soporte para catálogo de fuentes Windows y carpeta `fonts/` (`fontsdir`); transiciones que queden inválidas al editar clips se limpian automáticamente con aviso.

## Aprendizajes y errores a evitar
- En Windows, tras instalar `Gyan.FFmpeg` con `winget`, usar fallback en `%LOCALAPPDATA%\Microsoft\WinGet\Links` (`binaries.py`); y si `videdit-mcp.exe` está activo en Antigravity, usar `uv run --no-sync` para evitar bloqueo `os error 32` al reescribir `.exe`.
- Para encadenar `xfade` sin errores de timebase, usar siempre `settb=AVTB`; en `ass=filename='...'` en Windows escapar `:` como `\:` sobre ruta POSIX.
- En `mcp 2.x` (`mcp==2.4.1`), `FastMCP` pasó a `MCPServer` (`mcp.server.mcpserver`) y `CallToolResult` expone `.structured_content`.
- `faster-whisper 1.2.1` + `av 19.1.0` falla en `av.open(metadata_errors="ignore")`; `transcribe.py` carga el WAV 16 kHz PCM16 directo con `wave` + `numpy` (`float32`), evitando PyAV por completo.

## Próximos pasos
- Tras aprobación del usuario: comitear/pushear Spec 006 en `spec/006-fix-ui-audio-track-playback` y mergear a `main` con tag `v0.6.261226`.
