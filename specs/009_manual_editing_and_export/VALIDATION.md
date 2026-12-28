# VALIDATION — Spec 009: Edición manual en timeline, subtítulos y exportación (`v0.9.281226`)

## Fecha
2026-12-28

## Criterios de finalización verificados
- [x] **RF-1 / RF-2 / RF-4 (Arrastre de bordes y desplazamiento en timeline):** Implementado módulo puro `ui/src/timeline_drag.ts` e integrado en `ui/src/main.ts` con tiradores `.resize-handle.left` / `.resize-handle.right`, feedback flotante en vivo y commit único en `pointerup`.
- [x] **RF-3 (Recorte numérico en Inspector):** Añadidos `Inicio origen (s)` y `Fin origen (s)` en el inspector de Audio/Música y resumen de duración/máximo en el inspector de Video.
- [x] **RF-5 (Panel completo de Subtítulos):** Añadidas pestañas `Propiedades` / `Subtítulos (N)` en el inspector con estilo global, selector de fuente (`font`), `burn_in`, creación en cabezal y lista cronológica editable con salto rápido (`▶`), guardado y borrado.
- [x] **RF-6 / RF-7 / RF-8 (Exportación y descargas MP4 + SRT):** Modal de exportación mejorado con resumen del proyecto, barra de progreso indeterminada, exportación simultánea opcional de `.srt`, descarga directa de MP4 (`GET /api/render/{job_id}/download`), descarga directa de `.srt` (`GET /api/subtitles/export.srt`) y guardado en disco (`POST /api/subtitles/export`), con manejo HTTP 400/404/409.
- [x] **Versionado:** Actualizado a `0.9.281226` en `pyproject.toml`, `src/videdit/__init__.py`, `ui/package.json` y `ui/src/bridge.ts`.

## Resultados de pruebas
- **Build UI (`npm --prefix ui run build`):** `tsc --noEmit && vite build` → `src/videdit/ui_dist/index.html` (`523.17 kB`, 0 errores TS).
- **Tests Node (`node --test --experimental-strip-types ui/src/audio_sync.test.ts ui/src/timeline_drag.test.ts`):** **10 passed, 0 failed**.
- **Tests Python (`uv run --no-sync pytest`):** **39 existentes + 3 nuevos en `tests/test_phase9_manual_editing_and_export.py` = 42 passed, 0 failed**.
