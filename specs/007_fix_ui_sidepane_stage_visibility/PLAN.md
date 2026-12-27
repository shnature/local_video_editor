# PLAN — Spec 007 (Visibilidad del reproductor y layout responsive en el Side Pane)

Plan técnico detallado para implementar y validar **RF-1** a **RF-11** de `specs/007_fix_ui_sidepane_stage_visibility/spec.md` en la rama `spec/007-fix-ui-sidepane-stage-visibility` (versión `0.7.261226`).

---

## 1. Archivos a crear y modificar

### Nuevos archivos
- `ui/src/video_sync.ts` — Lógica pura y testable de sincronización del elemento `<video>` de escenario (`syncVideoElement`, gestión de `readyState` / `loadedmetadata` diferido, detección de errores de carga/códec y cálculo de estado).
- `ui/src/video_sync.test.ts` — Pruebas unitarias en Node (`node --test`) cubriendo carga inicial, `source_in > 0` antes/después de `loadedmetadata`, corrección de deriva, silencio/volumen, cambio de clip y manejo de errores de decodificación.

### Archivos modificados
- `ui/src/styles.css` — Contención estricta de CSS Grid/Flex (`grid-template-columns: minmax(0, 1fr)`, `min-width: 0`), contenedor `.stage-bounds` con `container-type: size` para relación de aspecto exacta `9:16` / `16:9`, capas `z-index` explícitas (`blur-backdrop: 1`, `stage-media: 2`, `media-error-banner: 2`, `overlay-layer: 3`, `safe-zones: 4`), escalado legible de subtítulos/textos, banner de error de decodificación y diseño responsive para viewports estrechos (`<= 760px`) con inspector desplegable.
- `ui/src/main.ts` — Integración de `syncVideoElement` (sin destruir `<video>` en `togglePlay()` ni al terminar la reproducción), contenedor `.stage-bounds` con dimensiones exactas `cqw`/`cqh`, botón de alternancia **Inspector** en paneles estrechos, escucha de `loadedmetadata`/`error`/`loadeddata` sobre `<video>`/`<img>` y visualización del banner `.media-error-banner`.
- `ui/src/bridge.ts` — Actualizar versión de MCP App a `0.7.261226`.
- `ui/package.json` — Actualizar versión a `0.7.261226` e incluir `src/video_sync.test.ts` en `"test"`.
- `src/videdit/server/streaming.py` — Añadir cabecera `Cross-Origin-Resource-Policy: cross-origin` en `build_range_response`.
- `src/videdit/server/app.py` — Añadir cabecera `Cross-Origin-Resource-Policy: cross-origin` en `/api/thumbnails/{media_id}`.
- `src/videdit/ui_dist/index.html` — Recompilar bundle single-file mediante `npm run build` en `ui/`.
- `pyproject.toml`, `src/videdit/__init__.py` — Actualizar versión a `0.7.261226`.
- `tests/test_server_and_ui.py` — Verificar cabecera `Cross-Origin-Resource-Policy: cross-origin` en medios y miniaturas, y presencia de las reglas críticas de contención/capas en `ui_dist/index.html`.

---

## 2. Detalle técnico por componente

### 2.1 Contención de Grid y layout responsive (`ui/src/styles.css`)
- **Raíz `.layout`:**
  - `display: grid; grid-template-columns: minmax(0, 1fr); grid-template-rows: auto minmax(0, 1fr) 210px; width: 100%; max-width: 100%; height: 100vh; overflow: hidden;`
  - Todos los hijos directos (`.topbar`, `.workspace`, `.timeline-panel`) y subcontenedores (`.stage-wrap`, `.stage-bounds`, `.inspector`, `.timeline-scroll`) llevarán `min-width: 0;`.
  - De este modo, `.timeline-scroll` absorbe íntegramente el scroll horizontal de `trackWidth` sin expandir jamás `.layout` ni `.workspace`.
- **Contención exacta de `.stage`:**
  - `.stage-wrap` ocupa `100%` de su celda con `padding: 10px` y contiene `.stage-bounds { width: 100%; height: 100%; container-type: size; display: flex; align-items: center; justify-content: center; min-width: 0; min-height: 0; }`.
  - `.stage` usa `container-type: inline-size;` y recibe por clase (`.stage.vertical` o `.stage.landscape`):
    - `.stage.vertical`: `width: min(100cqw, calc(100cqh * 9 / 16)); aspect-ratio: 9 / 16;`
    - `.stage.landscape`: `width: min(100cqw, calc(100cqh * 16 / 9), 960px); aspect-ratio: 16 / 9;`
  - Garantiza dimensiones exactas y centradas para cualquier tamaño de Side Pane sin distorsión ni recorte.
- **Orden de capas (`z-index`) y legibilidad:**
  - `.stage .blur-backdrop { z-index: 1; }`
  - `.stage .stage-media { z-index: 2; }` (aplicado tanto a `#stage-video` como a `#stage-image`)
  - `.stage .media-error-banner { z-index: 2; }`
  - `.overlay-layer { z-index: 3; }`
  - `.safe-zones { z-index: 4; }`
  - Tamaños de fuente adaptativos con `clamp(...)` en `.text-overlay-item` y `.subtitle-overlay` usando `cqw` de `.stage`.
- **Modo estrecho (`@media (max-width: 760px)`):**
  - `.layout { grid-template-rows: auto minmax(0, 1fr) 190px; }`
  - `.topbar` permite `flex-wrap: wrap` con espaciado compacto.
  - `.workspace { grid-template-columns: minmax(0, 1fr); }`
  - `.inspector` permanece oculto salvo cuando `.workspace.inspector-open` está activa, en cuyo caso se muestra como panel lateral superpuesto a la derecha (`position: absolute; top: 0; right: 0; bottom: 0; width: min(290px, 88%); z-index: 20;`) con botón de cierre rápido (`✕`).
  - Botón `#btn-toggle-inspector` en `.topbar` visible solo en `<= 760px` (`.narrow-only`).

### 2.2 Sincronización estable de `<video>` (`ui/src/video_sync.ts` y `ui/src/main.ts`)
- `syncVideoElement(videoEl, params)`:
  - Cuando cambia `media_id` o `src`, asigna `videoEl.preload = "auto"`, `videoEl.src = url`, `videoEl.dataset.mediaId = mediaId` y guarda `pendingSeek = localTime` (en `dataset.pendingSeek`).
  - Aplica `display = "block"`, `objectFit`, `muted`, `volume = clamp(0, 1)`.
  - Si `videoEl.readyState >= 1` (`HAVE_METADATA`): aplica seek solo si `!isPlaying` o `Math.abs(videoEl.currentTime - localTime) > 0.25`.
  - Si `videoEl.readyState < 1`: guarda `dataset.pendingSeek = String(localTime)` sin forzar `currentTime` 60 veces por segundo; el listener `loadedmetadata` de `#stage-video` aplica ese `pendingSeek` de inmediato al cargar los metadatos.
  - Controla `play()` (capturando rechazos) y `pause()` según `isPlaying`.
- En `ui/src/main.ts`:
  - `togglePlay()` y el fin de reproducción en `tickPlayback()` actualizan el texto de `#btn-play` y sincronizan medios **sin invocar `render()`**, preservando intacto el elemento `<video>` y su buffer.
  - Al pulsar un bloque del timeline en viewport estrecho (`<= 760px`), se selecciona el bloque y se abre el inspector (cerrable en cualquier momento con `✕` o el botón **Inspector**).
  - Los listeners `error` y `loadeddata` en `#stage-video` / `#stage-image` actualizan el banner `.media-error-banner` (p. ej. si el WebView no soporta un códec como HEVC/H.265), sin bloquear subtítulos ni audio.

### 2.3 Cabeceras HTTP (`streaming.py` y `app.py`)
- Incluir `"Cross-Origin-Resource-Policy": "cross-origin"` en `base_headers` de `build_range_response` y en los headers de `FileResponse` de `/api/thumbnails/{media_id}`.

---

## 3. Pasos de implementación y validación

1. **Paso 1:** Actualizar versión a `0.7.261226` en `pyproject.toml`, `src/videdit/__init__.py`, `ui/package.json` y `ui/src/bridge.ts`.
2. **Paso 2:** Implementar `ui/src/video_sync.ts` y `ui/src/video_sync.test.ts`; ejecutar `npm test` en `ui/`.
3. **Paso 3:** Actualizar `ui/src/styles.css` y `ui/src/main.ts`, compilar `src/videdit/ui_dist/index.html` (`npm run build` en `ui/`).
4. **Paso 4:** Añadir `Cross-Origin-Resource-Policy: cross-origin` en `src/videdit/server/streaming.py` y `src/videdit/server/app.py`, ampliar `tests/test_server_and_ui.py` y ejecutar `.venv\Scripts\pytest.exe -v`.
5. **Paso 5 (Verificación real en Chromium):** Comprobar en Microsoft Edge headless con el HTML compilado real (`src/videdit/ui_dist/index.html`) + servidor FastAPI real con un video MP4 y subtítulos reales (timeline largo `trackWidth >= 3000 px`) que:
   - `.stage`, `#stage-video`, `#overlay-layer` y `.subtitle-overlay` tienen bounding boxes válidos y **100% dentro del viewport** en `380×750`, `480×750`, `600×750` y `1280×750` (tanto en `9:16` como en `16:9`).
   - Capturar y revisar visualmente capturas PNG del Side Pane (`480×750` en 9:16 y 16:9) confirmando que el video y los subtítulos se ven centrados y nítidos.
6. **Paso 6:** Actualizar plugin local (`install-plugin`), documentar resultados en `specs/007_fix_ui_sidepane_stage_visibility/VALIDATION.md`, actualizar `MEMORY.md` y `DEV_LOG.md`, y solicitar aprobación al usuario antes de commit + push y merge a `main` (`v0.7.261226`).
