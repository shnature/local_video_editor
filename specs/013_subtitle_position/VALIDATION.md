# VALIDATION — Spec 013: Posición flexible de subtítulos (`v0.13.281226`)

## Fecha
2026-12-28

## Criterios de finalización verificados
- [x] **RF-1 / RF-2 (Modelo y validación):** Ampliado `SubtitlesConfig` con `position` (`bottom_safe` por defecto), `x` e `y`, con 100% compatibilidad hacia atrás en `project.json` existentes y validación de coordenadas personalizadas.
- [x] **RF-3 (ASS/FFmpeg):** `_subtitle_position_layout` en `ass_generator.py` genera alineación/márgenes de zonas seguras para `bottom_safe`, `lower_third`, `center`, `top_safe` y `Alignment=5` + `{\pos(px,py)}` para `custom`. Verificado con render real de fotogramas (`render_preview_frame`).
- [x] **RF-4 (Core, MCP, REST, CLI y Skill):** `set_subtitle_style` soporta `position`, `x` e `y` en `editor.py`, herramienta MCP `set_subtitle_style`, `PATCH /api/subtitles/style`, CLI `videdit subtitle style` y `SKILL.md`.
- [x] **RF-5 / RF-6 / RF-7 (UI manual):** Selector de posición + sliders `X% / Y%` en el inspector y arrastre directo del subtítulo sobre la vista previa del video (con badge en vivo y commit único en `pointerup`) usando `ui/src/subtitle_position.ts`.
- [x] **Versionado:** Actualizado a `0.13.281226` en `pyproject.toml`, `src/videdit/__init__.py`, `ui/package.json` y `ui/src/bridge.ts`.

## Resultados de pruebas
- **Build UI (`npm --prefix ui run build`):** `tsc --noEmit && vite build` → `src/videdit/ui_dist/index.html` (`553.20 kB`, 0 errores TS).
- **Tests Node (`node --test --experimental-strip-types ui/src/*.test.ts`):** **25 passed, 0 failed** (incluyendo 3 nuevos en `subtitle_position.test.ts`).
- **Tests Python (`uv run --no-sync pytest`):** **52 passed, 0 failed** en `19.32s` (incluyendo 3 nuevos en `tests/test_phase13_subtitle_position.py`).
