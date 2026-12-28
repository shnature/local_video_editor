# MEMORY.md — Editor de Video Local (Antigravity)
Memoria del proyecto entre sesiones. Máximo ~50 líneas: resume o elimina lo que ya no aporte.

## Estado actual
- **Fases 1–5 + fix ASR + Specs 006–008 (`v0.8.261226`) mergeadas en `main` con tags en `origin`.**
- **Spec 009 (`v0.9.281226`) implementada y validada** en rama `spec/009-manual-editing-and-export`: edición manual en timeline mediante arrastre de bordes (`trim-left`/`trim-right`) y desplazamiento (`move`) para video, audio, música, imágenes, textos y subtítulos (`ui/src/timeline_drag.ts`), campos `source_in`/`source_out` en inspector de Audio/Música, pestaña dedicada `Subtítulos (N)` con lista cronológica editable y selector de fuente global, y modal de exportación mejorado con resumen, progreso, exportación `.srt` y descargas directas (`GET /api/render/{job_id}/download`, `GET /api/subtitles/export.srt`, `POST /api/subtitles/export`). Validado con `10` tests Node + `42` tests Python en verde. Pendiente aprobación para commit/push y merge a `main`.
- Entorno: `uv 0.13.12` (`.venv` Python 3.12.12), `Gyan.FFmpeg 9.1`, `Node v26.15.0` / `npm 11.21.3`.

## Decisiones (y por qué)
- **Enfoque AI-First (`project.json` + Servidor MCP + Skill):** edición determinista y no destructiva desde Google Antigravity.
- **Stack ligero y local (Python 3.11+ + FFmpeg/FFprobe + UI single-file):** sin Electron ni servicios en la nube.
- **Textos y subtítulos vía ASS + filtro `ass` de FFmpeg; imágenes superpuestas (`image_track`) compuestas antes de ASS** para que los subtítulos queden siempre legibles encima.
- **Arrastre en timeline con lógica pura (`timeline_drag.ts`) y commit único en `pointerup`:** mantiene 60 fps en UI, un único paso en `undo/redo` y alta testabilidad.
- **Spec-Driven Development en todo desarrollo:** `spec.md` → `PLAN.md` → Implementación → Validación en `specs/<Nombre_spec>/`, una rama por spec, versión `0.<n>.<DDMMAA>`, commits con aprobación previa + `git push` automático.

## Aprendizajes y errores a evitar
- En Windows, usar fallback WinGet en `binaries.py`; si `videdit-mcp.exe` está activo, usar `uv run --no-sync` para evitar `os error 32`.
- En Windows, `mimetypes.guess_type` no reconoce `.webp`; mantener `_MIME_FALLBACKS` en `streaming.py`.
- Para `xfade` usar `settb=AVTB`; en `ass=filename='...'` escapar `:` como `\:` sobre ruta POSIX.
- En `mcp 2.x`, usar `MCPServer` y `.structured_content`.
- `faster-whisper 1.2.1` + `av 19.1.0` falla en `metadata_errors`; `transcribe.py` lee WAV 16 kHz PCM16 directo con `wave` + `numpy`.
- En CSS Grid con timeline ancho (`trackWidth`), declarar siempre `grid-template-columns: minmax(0, 1fr)` en `.layout` y `min-width: 0` en sus hijos.

## Próximos pasos
- Tras aprobación del usuario: comitear/pushear Spec 009 en `spec/009-manual-editing-and-export` y mergear a `main` con tag `v0.9.281226`.
