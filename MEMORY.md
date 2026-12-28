# MEMORY.md — Editor de Video Local (Antigravity)
Memoria del proyecto entre sesiones. Máximo ~50 líneas: resume o elimina lo que ya no aporte.

## Estado actual
- **Fases 1–5 + fix ASR + Specs 006–009 (`v0.9.281226`) mergeadas en `main` con tags en `origin`.**
- **Spec 010 (`v0.10.281226`) implementada y validada** en rama `spec/010-preview-transitions-and-fades`: previsualización en vivo de las 6 transiciones (`crossfade`, `fade_black`, `slide_left`, `slide_right`, `wipe_left`, `wipe_right`) y `fade_in`/`fade_out` (visual y de audio) en el reproductor mediante doble capa por paridad (`ui/src/stage_compose.ts`, `#stage-layer-0`/`#stage-layer-1`), tanto en `Play` como en pausa (*scrubbing*). También actualizado `AGENTS.md` con aprobación obligatoria por fase SDD. Validado con `15` tests Node + `42` tests Python en verde. Pendiente aprobación para commit/push y merge a `main`.
- Entorno: `uv 0.13.12` (`.venv` Python 3.12.12), `Gyan.FFmpeg 9.1`, `Node v26.15.0` / `npm 11.21.3`.

## Decisiones (y por qué)
- **Enfoque AI-First (`project.json` + Servidor MCP + Skill):** edición determinista y no destructiva desde Google Antigravity.
- **Stack ligero y local (Python 3.11+ + FFmpeg/FFprobe + UI single-file):** sin Electron ni servicios en la nube.
- **Textos y subtítulos vía ASS + filtro `ass` de FFmpeg; imágenes superpuestas (`image_track`) compuestas antes de ASS** para que los subtítulos queden siempre legibles encima.
- **Arrastre en timeline (`timeline_drag.ts`) y composición de escenario en doble capa por paridad (`stage_compose.ts`):** lógica pura sin DOM, 60 fps en UI y sin recarga/parpadeo al salir de transiciones.
- **Spec-Driven Development paso a paso:** preguntas al elaborar `spec.md` + aprobación explícita antes de cada fase (`spec.md` → `PLAN.md` → Implementación → Validación), una rama por spec, versión `0.<n>.<DDMMAA>`, commits con aprobación previa + `git push`.

## Aprendizajes y errores a evitar
- En Windows, usar fallback WinGet en `binaries.py`; si `videdit-mcp.exe` está activo, usar `uv run --no-sync` para evitar `os error 32`.
- En Windows, `mimetypes.guess_type` no reconoce `.webp`; mantener `_MIME_FALLBACKS` en `streaming.py`.
- Para `xfade` usar `settb=AVTB`; en `ass=filename='...'` escapar `:` como `\:` sobre ruta POSIX.
- En `mcp 2.x`, usar `MCPServer` y `.structured_content`.
- `faster-whisper 1.2.1` + `av 19.1.0` falla en `metadata_errors`; `transcribe.py` lee WAV 16 kHz PCM16 directo con `wave` + `numpy`.
- En CSS Grid con timeline ancho (`trackWidth`), declarar siempre `grid-template-columns: minmax(0, 1fr)` en `.layout` y `min-width: 0` en sus hijos.

## Próximos pasos
- Tras aprobación del usuario: comitear/pushear Spec 010 en `spec/010-preview-transitions-and-fades` y mergear a `main` con tag `v0.10.281226`.
