# Validación — Spec 001 (Fase 1: Núcleo y Render Básico)

- **Fecha:** 2026-12-26
- **Entorno:** Windows 11, `uv 0.13.12`, Python 3.12.12 (`.venv`), `pydantic 2.14.4`, `pytest 9.2.0`, `FFmpeg 9.1` / `FFprobe 9.1` (`Gyan.FFmpeg`).

## Cobertura de requisitos funcionales
| Requisitos | Estado | Evidencia |
| :--- | :---: | :--- |
| **RF-1 a RF-4** (Modelo `project.json`, presets 16:9 y 9:16, validación y guardado atómico) | ✅ | `tests/test_models.py` |
| **RF-5 a RF-8** (`ffprobe`, importación no destructiva, rutas relativas/absolutas, deduplicación y errores) | ✅ | `tests/test_models.py`, `tests/test_editor.py`, `tests/test_integration_render.py` |
| **RF-9 a RF-14** (`add`, `trim`, `split`, `move`, `update`, `remove`, cálculo de timeline y validaciones) | ✅ | `tests/test_editor.py` |
| **RF-15 a RF-18** (Compilación FFmpeg `cover`/`fit`/`blur_bg`, normalización de audio/silencio, render MP4 H.264/AAC y protección no destructiva) | ✅ | `tests/test_compiler.py`, `tests/test_integration_render.py` |
| **RF-19** (CLI `videdit` en español) | ✅ | `tests/test_cli.py`, `uv run videdit --help` |

## Pruebas ejecutadas
- `uv run pytest -v`: **13 passed, 0 warnings**.
- Integración real con `ffmpeg`/`ffprobe` verificada para **YouTube 16:9 (`1920x1080`)** e **Instagram Reels 9:16 (`1080x1920`)** combinando video con audio, video mudo vertical e imagen estática con los 3 modos de encuadre (`cover`, `fit`, `blur_bg`), `trim`, `split`, `move` y rutas con espacios en Windows.
- Comprobado que ningún archivo de entrada se modifica durante importación ni render.
