# Validación — Spec 002 (Fase 2: Transiciones, Audio Auxiliar, Textos, Subtítulos y Previews)

- **Fecha:** 2026-12-26
- **Rama:** `spec/002-fase2-transiciones-textos-subtitulos`
- **Versión:** `0.2.261226`
- **Entorno:** Windows 11, `uv 0.13.12`, Python 3.12.12 (`.venv`), `pydantic 2.14.4`, `pytest 9.2.0`, `FFmpeg 9.1` / `FFprobe 9.1`.

## Cobertura de requisitos funcionales
| Requisitos | Estado | Evidencia |
| :--- | :---: | :--- |
| **RF-1 a RF-5** (Transiciones `xfade`/`acrossfade`, solapamiento en timeline, limpieza automática con avisos, `fade_in`/`fade_out`) | ✅ | `tests/test_phase2_core.py`, `tests/test_ass_and_compiler_p2.py`, `tests/test_integration_phase2.py` |
| **RF-6 a RF-8** (`audio_track` CRUD y mezcla `amix` sin alargar el video) | ✅ | `tests/test_phase2_core.py`, `tests/test_ass_and_compiler_p2.py`, `tests/test_integration_phase2.py` |
| **RF-9 a RF-11** (`text_track` con `Segoe UI` + catálogo/carpeta `fonts/` y zonas seguras Reels 9:16) | ✅ | `tests/test_phase2_core.py`, `tests/test_ass_and_compiler_p2.py`, verificación visual |
| **RF-12 a RF-15** (`.srt` import/export con BOM/CRLF, subtítulos CRUD, generador `.ass` y escapado Windows) | ✅ | `tests/test_phase2_core.py`, `tests/test_ass_and_compiler_p2.py`, `tests/test_integration_phase2.py` |
| **RF-16 a RF-18** (Cadena `xfade`/`acrossfade` con `settb=AVTB` y `render_preview_frame`) | ✅ | `tests/test_integration_phase2.py`, verificación visual |
| **RF-19 a RF-20** (Retrocompatibilidad Fase 1 y CLI ampliada) | ✅ | `tests/test_phase2_core.py`, `tests/test_integration_phase2.py` |

## Pruebas automatizadas
- `uv run pytest -v` → **25 passed in 9.28s, 0 warnings** (13 tests de Fase 1 + 12 tests nuevos de Fase 2).
- Renders reales verificados con `ffprobe` en **YouTube 16:9 (`1920x1080`)** e **Instagram Reels 9:16 (`1080x1920`)** combinando 3 clips con 2 transiciones (`crossfade` + `slide_left`), música de fondo más larga que el video recortada exactamente a `3.50s`, textos y subtítulos `.ass` en rutas con espacios en Windows.

## Verificación visual de fotogramas
Inspeccionados fotogramas generados con `render_preview_frame`:
- **YouTube 16:9 (`youtube_classic` + `top_safe`):** tipografía `Segoe UI` nítida, caracteres españoles (`á`, `ó`, `¡`, `ñ`), caja semitransparente limpia y subtítulo inferior centrado sin recortes.
- **Instagram Reels 9:16 (`reels_bold` + `top_safe`):** título respetando zona segura superior (≥ 12%) y subtítulo en negrita con contorno grueso legible respetando zona segura inferior (≥ 22%) y margen derecho (≥ 14%).
