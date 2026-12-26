# Spec 007 — Visibilidad del reproductor (video y subtítulos) y layout responsive en el Side Pane de Antigravity

## Contexto y objetivo
Al abrir la interfaz visual ligera (`ui/`, usada tanto en el Side Pane MCP App de Antigravity como en `videdit ui`) con un proyecto que tiene clips en el timeline, **no se ven los videos ni los subtítulos** y únicamente se escucha el audio al pulsar **Reproducir**.

El análisis en Chromium reveló una **causa raíz crítica de layout CSS** agravada por tres problemas secundarios:
1. **Desbordamiento horizontal del CSS Grid (causa raíz):** `.layout` define `grid-template-rows: 48px 1fr 220px` sin `grid-template-columns: minmax(0, 1fr)`, y `.timeline-panel` carece de `min-width: 0`. Cuando el timeline supera el ancho de la ventana (`trackWidth = totalDur * pxPerSecond + 120`, p. ej. `2000 px` para ~20 s o `5500 px` para 60 s), la columna implícita `auto` del grid entero se expande a `trackWidth + 96 px`. En consecuencia, `.workspace` y `.stage-wrap` se estiran miles de píxeles a la derecha, `.stage` (centrado horizontalmente dentro de `.stage-wrap` y contenedor de `<video>`, `<img>`, textos y subtítulos) queda desplazado completamente **fuera de pantalla** (p. ej. `x = 800 px` en un Side Pane de `480 px`), junto con `.inspector` (`x = 1806 px`) y los controles derechos de `.topbar`, quedando recortados por `html, body, #app { overflow: hidden }`. Sin embargo, el botón `▶ Reproducir` está en `x = 12 px` (visible a la izquierda), por lo que al pulsarlo el audio suena normalmente mientras el viewport muestra solo el margen vacío izquierdo de `.stage-wrap`.
2. **Layout no adaptado a paneles estrechos (Side Pane `≤ 760 px`):** Incluso corrigiendo el desbordamiento, `.workspace` fija `grid-template-columns: 1fr 290px` y `.topbar` no hace *wrap*, dejando al reproductor casi sin espacio en un Side Pane de `380–580 px`.
3. **Cálculo de relación de aspecto de `.stage` impreciso:** `height: 100%` (9:16) o `width: min(100%, 720px)` (16:9) combinados con `max-width/max-height: 100%` deforman el contenedor cuando la dimensión limitante es el eje opuesto.
4. **Destrucción del elemento `<video>` al pulsar Play/Pausa y errores silenciosos:** `togglePlay()` invoca `render()` (`root.innerHTML = ...`), destruyendo `<video>` justo al iniciar la reproducción, provocando una recarga desde 0 y múltiples intentos de `currentTime` antes de `loadedmetadata`; además, `#overlay-layer` no define `z-index` explícito sobre la capa compositada del `<video>` y los fallos de carga/códec de `<video>` se silencian sin aviso al usuario.

El objetivo de esta spec (`v0.7.261226`, rama `spec/007-fix-ui-sidepane-stage-visibility`) es garantizar que el escenario de vista previa (video, imágenes, textos, subtítulos y zonas seguras) y los controles principales permanezcan siempre visibles, proporcionados y funcionales en cualquier ancho de ventana, especialmente en el Side Pane de Antigravity.

## Usuarios / actores
- **Usuario personal (creador):** previsualiza videos (16:9 y 9:16), textos y subtítulos directamente en el Side Pane de Antigravity o en el navegador local sin importar la duración del proyecto ni el ancho del panel.
- **Google Antigravity (agente IA):** abre o actualiza la vista del editor mediante `open_editor_ui` y herramientas MCP sabiendo que el usuario ve inmediatamente el video y los subtítulos sincronizados.

## Historias de usuario
- **H1:** Como usuario en el Side Pane de Antigravity, quiero ver siempre centrado el reproductor de video junto con los subtítulos y textos activos aunque el proyecto dure 20 segundos o 10 minutos, sin que nada se salga de la pantalla.
- **H2:** Como usuario en un panel lateral estrecho, quiero disponer de la barra superior completa (preset, deshacer/rehacer, zonas seguras, exportar), poder consultar/editar el inspector sin aplastar el video y desplazarme horizontalmente solo dentro del timeline.
- **H3:** Como usuario, quiero que pulsar **Reproducir / Pausa** sea fluido sin parpadeos ni recarga del `<video>`, y recibir un aviso claro en pantalla si un archivo de video usa un códec que el navegador/WebView no puede decodificar.

## Requisitos funcionales (criterios de aceptación en EARS)

### 1. Contención del Grid y visibilidad garantizada del escenario
- **RF-1:** EL SISTEMA restringirá el ancho de `.layout`, `.topbar`, `.workspace`, `.stage-wrap`, `.inspector` y `.timeline-panel` al ancho real del viewport (`grid-template-columns: minmax(0, 1fr)` y `min-width: 0`), de modo que únicamente `.timeline-scroll` haga scroll horizontal cuando `trackWidth` supere el ancho visible.
- **RF-2:** MIENTRAS exista un proyecto cargado con cualquier duración (p. ej. 5 s, 30 s, 5 min) y cualquier nivel de zoom del timeline, EL SISTEMA mantendrá el contenedor `.stage` (video/imagen, `#overlay-layer` con textos y subtítulos, y zonas seguras) completamente dentro del área visible de `.stage-wrap` (`left >= 0`, `right <= viewportWidth`, `width > 0`, `height > 0`).

### 2. Relación de aspecto exacta y layout responsive para el Side Pane
- **RF-3:** EL SISTEMA calculará las dimensiones de `.stage` respetando de forma exacta la relación de aspecto del proyecto (`16:9` o `9:16`) contenida dentro del espacio disponible de `.stage-wrap` (sin deformar ni recortar el encuadre ni en contenedores anchos ni en contenedores altos/estrechos).
- **RF-4:** CUANDO el ancho del viewport sea estrecho (`<= 760px`, caso habitual del Side Pane de Antigravity), EL SISTEMA adaptará el layout para:
  - permitir *wrap* limpio en `.topbar` (manteniendo accesibles preset, deshacer/rehacer, zonas seguras, inspector y exportar),
  - dar el 100% del ancho de `.workspace` a `.stage-wrap` cuando el inspector esté oculto, y ofrecer un botón de alternancia **Inspector** (oculto por defecto en modo estrecho y abrible manualmente o al pulsar un bloque si el usuario lo desea, con cierre rápido) sin colapsar el escenario.
- **RF-5:** CUANDO el ancho del viewport sea amplio (`> 760px`), EL SISTEMA mantendrá la disposición de dos columnas (`stage` + `inspector` de `290 px` a la derecha).

### 3. Reproducción estable de `<video>`, capas de subtítulos y diagnóstico de códec
- **RF-6:** CUANDO el usuario pulse **Reproducir** o **Pausa**, EL SISTEMA actualizará el estado del botón y sincronizará el reproductor **sin destruir ni recrear el DOM de `.stage` ni el elemento `<video>`**, evitando recargas innecesarias y cortes de imagen.
- **RF-7:** CUANDO cambie el `media_id` de `<video>` o se posicione el cabezal antes de que se hayan cargado los metadatos (`readyState < 1`), EL SISTEMA diferirá el ajuste exacto de `currentTime` al evento `loadedmetadata` (sin sobrescribir `currentTime` en cada frame mientras aún carga) para mostrar el fotograma correcto de inmediato.
- **RF-8:** EL SISTEMA asignará un orden explícito de capas (`z-index`) dentro de `.stage` (`blur-backdrop: 1`, `video/image: 2`, `#overlay-layer: 3`, `.safe-zones: 4`) y escalado legible de subtítulos/textos acorde al tamaño del escenario, garantizando que subtítulos y textos se dibujen siempre por encima del `<video>`.
- **RF-9:** SI el elemento `<video>` o `<img>` emite un error de carga o decodificación (p. ej. códec HEVC/H.265 no soportado por el WebView o archivo inaccesible), ENTONCES EL SISTEMA mostrará un aviso discreto y legible en español sobre `.stage` indicando que la vista previa no pudo decodificar ese archivo pero que audio, subtítulos y el render con FFmpeg siguen operativos (limpiando el aviso al cambiar a un clip válido).

### 4. Cabeceras HTTP y empaquetado unificado
- **RF-10:** EL SISTEMA añadirá la cabecera `Cross-Origin-Resource-Policy: cross-origin` en las respuestas de `/api/media/{media_id}` y `/api/thumbnails/{media_id}` para máxima compatibilidad con iframes aislados de MCP Apps.
- **RF-11:** EL SISTEMA recompilará `src/videdit/ui_dist/index.html` y actualizará la versión del paquete a `0.7.261226` (`pyproject.toml`, `src/videdit/__init__.py`, `ui/package.json` y `ui/src/bridge.ts`).

## Requisitos no funcionales
- **Cero nuevas dependencias externas:** Se resuelve exclusivamente con CSS moderno (Grid, Flexbox, Container Queries `cqw`/`cqh`), TypeScript y las dependencias ya existentes.
- **Testabilidad y verificación real en Chromium:** Además de tests unitarios (Node + `pytest`), se validará el bounding box real de `.stage`, `#stage-video`, `#overlay-layer` y `.subtitle-overlay` en Chromium headless para viewports estrechos (`380×750`, `480×750`, `600×750`) y anchos (`1280×750`), tanto en `9:16` como en `16:9` con timelines largos (`trackWidth >= 3000 px`).
- **Idioma:** Textos de la UI y avisos de diagnóstico en español; identificadores de código en inglés.

## Casos límite
- Proyecto largo (p. ej. 10 minutos → `trackWidth > 50 000 px`) en un Side Pane de `380 px` de ancho → `.stage` debe seguir centrado entre `0` y `380 px` y `.timeline-scroll` debe permitir scroll horizontal interno.
- Clip de video con `source_in > 0` (recortado) al abrir el proyecto → al cargar `loadedmetadata`, debe posicionarse en `source_in` y mostrar el primer fotograma correspondiente (no el segundo `0.0`).
- Proyecto con `subtitles.burn_in = false` → no muestra subtítulos en el overlay, coherente con el render; con `burn_in = true` (defecto) y subtítulos activos en `playhead`, deben renderizarse visibles sobre `.stage`.
- Video con códec no decodificable en Chromium (p. ej. HEVC/ProRes) + pista `audio_track` + subtítulos → el aviso de vista previa aparece en `.stage` sin ocultar los subtítulos ni interrumpir el audio.
- Cambio de preset `16:9` ↔ `9:16` en vivo → `.stage` recalcula su relación de aspecto sin distorsión.
- Redimensionamiento dinámico del Side Pane de Antigravity (arrastrar el divisor entre chat y panel lateral) → `.stage` y el layout se adaptan en vivo sin recargar la página.

## Fuera de alcance
- Transcodificación automática en segundo plano (proxy H.264) para reproducir códecs no soportados por Chromium (como HEVC/ProRes) en el reproductor HTML; se cubre en esta iteración mediante aviso claro al usuario y el flujo existente de `render_preview_frame` / `render_video` con FFmpeg.
- Reproducción en tiempo real de transiciones `xfade` dentro del reproductor HTML.

## Criterios de finalización
1. Corrección de contención Grid/Flex, tamaño exacto de `.stage` (`9:16` y `16:9`), `z-index` de capas y layout responsive para Side Pane (`<= 760px`) en `ui/src/styles.css` y `ui/src/main.ts`.
2. Reproducción estable sin destrucción de `<video>` en `togglePlay()`, manejo correcto de `loadedmetadata` y aviso de error de decodificación en `.stage`, con pruebas unitarias en `ui/src/` pasando (`npm test`).
3. Cabecera `Cross-Origin-Resource-Policy: cross-origin` en `streaming.py` y miniaturas en `app.py`, verificada por `pytest`.
4. Build limpio de `ui/` (`npm run build` → `src/videdit/ui_dist/index.html` `< 2 MiB`) y suite completa de pruebas en verde (`npm test` + `pytest`, 0 warnings).
5. Verificación real en Chromium headless confirmando que `.stage`, `#stage-video`, `#overlay-layer` y `.subtitle-overlay` tienen dimensiones válidas y permanecen dentro del viewport en `380×750`, `480×750`, `600×750` y `1280×750` (9:16 y 16:9, `trackWidth >= 3000 px`), además de captura visual de comprobación.
6. Plugin local actualizado (`install-plugin`), registro en `specs/007_fix_ui_sidepane_stage_visibility/VALIDATION.md`, actualización de `MEMORY.md` y `DEV_LOG.md`, y aprobación del usuario antes de commit/push y merge a `main` con tag `v0.7.261226`.

## Dudas abiertas
*(Sin dudas bloqueantes: la causa raíz fue reproducida y medida directamente en Chromium; el alcance es acotado y no requiere nuevas dependencias).*
