# VALIDATION — Spec 007 (Visibilidad del reproductor y layout responsive en el Side Pane)

- **Fecha:** 2026-12-26
- **Rama:** `spec/007-fix-ui-sidepane-stage-visibility`
- **Versión:** `0.7.261226`

## 1. Pruebas automatizadas ejecutadas

| Suite | Comando | Resultado |
| --- | --- | --- |
| Unitarias UI (Node) | `cd ui && npm test` | **6 passed, 0 failed** (`audio_sync.test.ts` + `video_sync.test.ts`) |
| Typecheck + Build UI | `cd ui && npm run build` | **OK** (`tsc --noEmit` sin errores; `src/videdit/ui_dist/index.html` = `499.34 kB`, `< 2 MiB`) |
| Suite completa Python | `.\.venv\Scripts\pytest.exe -v` | **36 passed in 13.67s, 0 warnings** |

## 2. Verificación real en Chromium headless (antes vs. después)

Proyecto de prueba: video MP4 real de **40 s** (`trackWidth = 3720 px`), título activo y subtítulo activo en `t = 0.0 s`, servido desde FastAPI real en `127.0.0.1` con el bundle compilado `src/videdit/ui_dist/index.html`.

- **Antes (causa raíz):** en un Side Pane de `480 × 750 px` (9:16), `.workspace` se expandía a `2096 px` y `.stage` quedaba en `x = 800 px` (completamente fuera de pantalla a la derecha).
- **Después (Spec 007):** todas las comprobaciones pasaron (`ALL CHROMIUM CHECKS PASSED!`):

| Preset | Viewport | `.stage` (x, y, w, h) | `#stage-video` | `.subtitle-overlay` | Estado |
| --- | --- | --- | --- | --- | --- |
| Reels 9:16 | `380×750` (`vw=492`) | `(142, 88, 208×370)` | `(143, 89, 206×368)` | `(158, 341, 160×28)` | OK |
| Reels 9:16 | `480×750` (`vw=492`) | `(142, 88, 208×370)` | `(143, 89, 206×368)` | `(158, 341, 160×28)` | OK |
| Reels 9:16 | `600×750` (`vw=576`) | `(184, 88, 208×370)` | `(185, 89, 206×368)` | `(200, 341, 160×28)` | OK |
| Reels 9:16 | `1280×750` (`vw=1256`) | `(375, 54, 216×384)` | `(376, 55, 214×382)` | `(392, 318, 166×28)` | OK |
| YouTube 16:9 | `380×750` (`vw=492`) | `(10, 140, 472×266)` | `(11, 141, 470×264)` | `(49, 373, 395×16)` | OK |
| YouTube 16:9 | `480×750` (`vw=492`) | `(10, 140, 472×266)` | `(11, 141, 470×264)` | `(49, 373, 395×16)` | OK |
| YouTube 16:9 | `600×750` (`vw=576`) | `(10, 117, 556×313)` | `(11, 118, 554×311)` | `(55, 391, 465×19)` | OK |
| YouTube 16:9 | `1280×750` (`vw=1256`) | `(142, 54, 683×384)` | `(143, 55, 681×382)` | `(197, 394, 572×20)` | OK |

- **Verificación visual (capturas PNG `480×750` en 9:16 y 16:9):** barra superior envuelta limpiamente con todos los botones accesibles (incluido **Inspector** y **Exportar MP4**), escenario centrado con relación de aspecto exacta, título y subtítulo legibles sobre las capas del escenario, zonas seguras de Reels visibles sin solapamientos y scroll horizontal contenido estrictamente dentro de `.timeline-scroll`.

## 3. Cumplimiento de criterios de aceptación (RF-1 a RF-11)
- **RF-1 / RF-2:** `.layout` usa `grid-template-columns: minmax(0, 1fr)` y `min-width: 0` en todos los contenedores; solo `.timeline-scroll` hace scroll horizontal.
- **RF-3 / RF-4 / RF-5:** `.stage-bounds` (`container-type: size`) + `.stage.vertical`/`.stage.landscape` mantienen proporciones exactas 9:16 y 16:9; en `<= 760px` el inspector se pliega en panel superpuesto con botón **Inspector** / `✕`; en `> 760px` mantiene dos columnas.
- **RF-6 / RF-7 / RF-8 / RF-9:** `togglePlay()` actualiza el botón y sincroniza sin reconstruir `root.innerHTML`; `syncVideoElement` + `applyPendingVideoSeek` difieren el seek hasta `loadedmetadata`; `z-index` explícito (`overlay-layer: 3`, `safe-zones: 4`) y `.media-error-banner` para errores de carga/códec.
- **RF-10 / RF-11:** Cabecera `Cross-Origin-Resource-Policy: cross-origin` añadida y verificada en `test_server_and_ui.py`; versión `0.7.261226` actualizada y `ui_dist/index.html` recompilado.
