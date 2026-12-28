# MEMORY.md — Editor de Video Local (Antigravity)
Memoria del proyecto entre sesiones. Máximo ~50 líneas: resume o elimina lo que ya no aporte.

## Estado actual
- **Fases 1–5 + fix ASR + Specs 006–012 (`v0.12.281226`) mergeadas en `main` con tags en `origin`.**
- **Spec 013 (`v0.13.281226`) implementada y validada** en rama `spec/013-subtitle-position`: posición global flexible de subtítulos (`bottom_safe`, `lower_third`, `center`, `top_safe` y `custom` con `x`/`y` en `[0.0, 1.0]`) en `SubtitlesConfig`, generador ASS (`{\pos(px,py)}`), `set_subtitle_style` (MCP, REST, CLI y `SKILL.md`), selector + sliders `X%/Y%` en el inspector y arrastre directo del subtítulo sobre la vista previa del video (`ui/src/subtitle_position.ts`). Validado con `25` tests Node + `52` tests Python en verde. Pendiente aprobación para commit/push y merge a `main`.
- Entorno: `uv 0.13.12` (`.venv` Python 3.12.12), `Gyan.FFmpeg 9.1`, `Node v26.15.0` / `npm 11.21.3`.

## Decisiones (y por qué)
- **Enfoque AI-First (`project.json` + Servidor MCP + Skill):** edición determinista y no destructiva desde Google Antigravity.
- **Stack ligero y local (Python 3.11+ + FFmpeg/FFprobe + UI single-file):** sin Electron ni servicios en la nube.
- **Textos y subtítulos vía ASS + filtro `ass` de FFmpeg; imágenes superpuestas (`image_track`) compuestas antes de ASS** para que los subtítulos queden siempre legibles encima.
- **Subida de medios por streaming binario (`request.stream()`) + selector nativo en subproceso aislado (`file_picker.py`):** cero dependencias nuevas (`python-multipart`), sin duplicar videos pesados al usar ruta local y sin bloqueos de hilos Tk.
- **Spec-Driven Development paso a paso:** preguntas al elaborar `spec.md` + aprobación explícita antes de cada fase (`spec.md` → `PLAN.md` → Implementación → Validación), una rama por spec, versión `0.<n>.<DDMMAA>`, commits con aprobación previa + `git push`.

## Aprendizajes y errores a evitar
- En Windows, usar fallback WinGet en `binaries.py`; si `videdit-mcp.exe` está activo, usar `uv run --no-sync` para evitar `os error 32`.
- En Windows, `mimetypes.guess_type` no reconoce `.webp` ni algunos formatos de audio; mantener `_MIME_FALLBACKS` en `streaming.py`.
- En Windows/Chromium con tema oscuro, declarar siempre `color-scheme: dark` y fondo/color explícitos en `select`/`option` para evitar menús desplegables blancos con texto blanco.
- Para `xfade` usar `settb=AVTB`; en `ass=filename='...'` escapar `:` como `\:` sobre ruta POSIX.
- En `mcp 2.x`, usar `MCPServer` y `.structured_content`.
- `faster-whisper 1.2.1` + `av 19.1.0` falla en `metadata_errors`; `transcribe.py` lee WAV 16 kHz PCM16 directo con `wave` + `numpy`.
- En CSS Grid con timeline ancho (`trackWidth`), declarar siempre `grid-template-columns: minmax(0, 1fr)` en `.layout` y `min-width: 0` en sus hijos.

## Próximos pasos
- Tras aprobación del usuario: comitear/pushear Spec 013 en `spec/013-subtitle-position` y mergear a `main` con tag `v0.13.281226`.
