# PLAN — Spec 005 (Fase 5: Auto-subtítulos Locales, Corte de Silencios y Plantillas de Estilo)

Plan técnico detallado para implementar y validar **RF-1** a **RF-12** de `specs/005_fase5_autosubtitulos_silencios_plantillas/spec.md` en la rama `spec/005-fase5-autosubtitulos-silencios-plantillas` (versión `0.5.261226`).

---

## 1. Archivos a crear y modificar

### Nuevos archivos
- `src/videdit/media/silence.py` — Detección de silencios vía FFmpeg `silencedetect`:
  - `TimeInterval` (dataclass: `start`, `end`, `duration`) y `SilenceReport` (`duration`, `silences`, `speech_segments`).
  - `detect_silences(file_path, noise_db=-35.0, min_duration=0.6, source_in=None, source_out=None, ffmpeg_bin=None) -> SilenceReport`: ejecuta `ffmpeg -i <file> -af silencedetect=noise={db}dB:d={dur} -f null -` (sin modificar el archivo), parsea `silence_start`/`silence_end` de `stderr`, recorta al rango `[source_in, source_out]` si aplica y calcula los segmentos activos complementarios.
  - `compute_padded_speech_segments(speech_segments, clip_start, clip_end, padding=0.12) -> list[TimeInterval]`: aplica `padding` en ambos extremos, acota a `[clip_start, clip_end]` y fusiona intervalos solapados o contiguos.
- `src/videdit/media/transcribe.py` — Transcripción automática local con `faster-whisper`:
  - `TranscriptSegment` (dataclass: `start`, `end`, `text`).
  - `extract_audio_wav(project, project_path, wav_path, media_id=None, ffmpeg_bin=None) -> Path`: extrae audio 16 kHz mono WAV desde un `media_id` concreto o desde el timeline completo del proyecto (reutilizando `build_render_command` / grafo de audio con `xfade`/`acrossfade` para mantener sincronización exacta con el video final).
  - `wrap_and_split_segments(segments, max_chars_per_line, max_lines=2) -> list[TranscriptSegment]`: envuelve texto limpio por palabras y, si un segmento excede `max_lines`, lo divide en sub-bloques con duración proporcional al número de caracteres.
  - `transcribe_audio_file(wav_path, model_size="small", language=None, device="cpu", compute_type="int8") -> tuple[list[TranscriptSegment], str | None]`: importa `faster_whisper.WhisperModel` perezosamente (capturando `ImportError` con mensaje claro en español).
  - `generate_auto_subtitles(project, project_path, media_id=None, model_size="small", language=None, max_chars_per_line=None, append=False, transcriber=None) -> tuple[list[SubtitleItem], str | None]`: orquesta extracción WAV temporal (borrada siempre en `finally`), transcripción, formateo según preset (`42` car. en 16:9 / `22` car. en 9:16) y actualización de `project.subtitles.items`.
- `src/videdit/core/templates.py` — Gestión de plantillas de estilo globales (`~/.videdit/templates.json`):
  - Modelo Pydantic `StyleTemplate(name, description, preset, fps, subtitle_style, subtitle_burn_in, subtitle_font, text_style, text_position, default_transition)`.
  - `default_templates_path() -> Path` (`Path.home() / ".videdit" / "templates.json"`).
  - `load_templates`, `save_templates` (guardado atómico con `os.replace`), `save_style_template`, `list_style_templates`, `delete_style_template`, `apply_style_template(project, name, apply_preset=False, apply_to_existing_texts=True)`.
- `tests/test_phase5_features.py` — Pruebas unitarias e integración reales:
  - Integración real con FFmpeg generando video sintético con `tono -> silencio -> tono`, verificando `detect_silences`, `remove_clip_silences` (reducción de duración + render verificable con `ffprobe`), casos sin silencio / todo silencio / clip sin audio.
  - Pruebas unitarias de `wrap_and_split_segments` (16:9 vs 9:16), extracción WAV de timeline con transiciones, `auto_subtitles` con backend mock y manejo de `ImportError`.
  - Pruebas CRUD y aplicación de `StyleTemplate` (guardado atómico, corrupción, `apply_preset`, `apply_to_existing_texts`).
  - Pruebas MCP + `undo`/`redo` para las 7 herramientas nuevas y prueba CLI de `silence`, `template` y `subtitle auto`.

### Archivos modificados
- `pyproject.toml`, `src/videdit/__init__.py` — Versión `0.5.261226` y `[project.optional-dependencies] asr = ["faster-whisper>=1.1"]`.
- `src/videdit/core/editor.py` — Añadir `remove_clip_silences(project, project_path, clip_id, noise_db=-35.0, min_duration=0.6, padding=0.12, warnings_out=None) -> list[VideoClip]`.
- `src/videdit/mcp_server/server.py` — Añadir 7 herramientas MCP (`detect_silences`, `remove_clip_silences`, `auto_subtitles`, `save_style_template`, `list_style_templates`, `apply_style_template`, `delete_style_template`).
- `src/videdit/cli.py` — Añadir subcomandos `silence` (`detect`, `cut`), `subtitle auto` y `template` (`save`, `list`, `apply`, `delete`).
- `antigravity-plugin/mcp_config.json` — Añadir `"--no-sync"` a los argumentos de `uv` para evitar bloqueos de `.exe` en Windows cuando el servidor MCP ya está corriendo.
- `antigravity-plugin/skills/video-editor/SKILL.md` — Documentar corte de silencios, auto-subtítulos locales y plantillas de estilo.
- `README.md` — Actualizar documentación bilingüe (ES/EN) reflejando el proyecto completo (Fases 1–5).

---

## 2. Plan de pasos de implementación y validación

1. **Paso 1:** Actualizar versión a `0.5.261226`, declarar extra `asr = ["faster-whisper>=1.1"]` en `pyproject.toml` e instalar `faster-whisper` en `.venv`.
2. **Paso 2:** Implementar `src/videdit/media/silence.py` y `remove_clip_silences` en `src/videdit/core/editor.py`.
3. **Paso 3:** Implementar `src/videdit/media/transcribe.py` y `src/videdit/core/templates.py`.
4. **Paso 4:** Integrar las 7 herramientas en `src/videdit/mcp_server/server.py`, los subcomandos en `src/videdit/cli.py`, `--no-sync` en `antigravity-plugin/mcp_config.json`, actualizar `SKILL.md` y `README.md`.
5. **Paso 5:** Escribir `tests/test_phase5_features.py` y ejecutar toda la suite (`.venv\Scripts\pytest.exe -v`, 0 warnings) + verificar importación real de `faster_whisper`.
6. **Paso 6:** Reinstalar plugin local (`install-plugin`), redactar `specs/005_fase5_autosubtitulos_silencios_plantillas/VALIDATION.md`, actualizar `MEMORY.md` y `DEV_LOG.md`.
7. **Paso 7:** Pedir aprobación del usuario para commit + push en `spec/005-fase5-autosubtitulos-silencios-plantillas` y posterior merge + tag `v0.5.261226` en `main`.
