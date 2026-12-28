# Spec 008 — Pista independiente de Música y soporte completo de Imágenes (overlays + secuenciales)

## Contexto y objetivo
Actualmente `videdit` dispone de una única pista visual de audio (`audio_track`), lo que provoca que cuando un proyecto combina narración/voz y música de fondo en el mismo tramo temporal, los bloques se superpongan visualmente en el mismo carril del timeline y sea incómodo gestionarlos por separado. Por otro lado, aunque el motor ya admite imágenes secuenciales en `video_track` (reemplazando el video durante `N` segundos), **no existe una pista de imágenes superpuestas (*image overlays*)** para colocar logos, capturas, gráficos o ilustraciones **encima del video** en un intervalo de tiempo, ni soporte de tipo MIME explícito para `.webp` en el servidor de medios en Windows.

El objetivo de esta spec (`v0.8.<DDMMAA>`, rama `spec/008-music-track-and-images`) es:
1. Incorporar un **segundo carril independiente de audio dedicado a Música** (separado del carril de Audio/Voz en el timeline, inspector, MCP, REST y CLI, con retrocompatibilidad total en `project.json`).
2. Incorporar una **pista de Imágenes superpuestas (`image_track`)** —con posición, tamaño/escala, opacidad y transparencia PNG/WebP— además de reforzar el soporte de imágenes secuenciales en `video_track` (`.png`, `.jpg`, `.jpeg`, `.webp`).

## Usuarios / actores
- **Usuario personal (creador):** monta videos de YouTube (16:9) o Instagram Reels (9:16) combinando narración en el carril de Audio, música de fondo en el carril de Música e imágenes superpuestas (capturas, logos, memes o gráficos explicativos) encima del video.
- **Google Antigravity (agente IA):** añade música de fondo en el carril `music` e inserta/posiciona imágenes superpuestas mediante herramientas MCP, pudiendo verificar el encuadre con `render_preview_frame` y la UI del Side Pane.

## Historias de usuario
- **H1:** Como creador, quiero tener un carril separado llamado **Música** además del carril de **Audio** para organizar narración/voz y música de fondo sin que se pisen visualmente en el timeline y controlar su volumen, fades y silencio de forma independiente.
- **H2:** Como creador, quiero añadir **imágenes superpuestas** (PNG con transparencia, JPG o WebP) encima del video durante un rango `[start, end]`, eligiendo posición y tamaño, para ilustrar explicaciones o colocar un logo sin cortar el video principal.
- **H3:** Como creador, quiero seguir pudiendo insertar imágenes a pantalla completa como clips secuenciales en `video_track` (incluyendo `.webp` en Windows) y ver todas las imágenes correctamente tanto en la vista previa de la UI como en el MP4 final.

## Requisitos funcionales (criterios de aceptación en EARS)

### 1. Segundo carril de audio dedicado a Música (con soporte de `loop`)
- **RF-1:** EL SISTEMA añadirá dos campos opcionales en `AudioClip`:
  - `track`: `"audio"` (por defecto, retrocompatible con `project.json` existentes) o `"music"`.
  - `loop`: `bool` (`false` por defecto, retrocompatible), que cuando es `true` repite automáticamente el segmento `[source_in, source_out]` del clip desde `start_at` hasta el final de la línea de tiempo (`total_duration`).
- **RF-2:** CUANDO se llame a `add_audio_clip` o `update_audio_clip` (en core, MCP, REST `/api/audio` y CLI `videdit audio`), EL SISTEMA aceptará los parámetros opcionales `track` (`"audio"` o `"music"`) y `loop` (`true`/`false`), y los persistirá en `project.json`.
- **RF-3:** EL SISTEMA mostrará en la interfaz visual (`ui/`) dos carriles diferenciados en el timeline: **Audio** (`track="audio"`) y **Música** (`track="music"`, con estilo visual distintivo e indicador de bucle `↻` cuando `loop=true`), permitiendo seleccionar, editar (carril, `loop`, volumen, `muted`, `fade_in`/`fade_out`) y eliminar bloques de cualquiera de los dos carriles.
- **RF-4:** MIENTRAS se previsualice en la UI (`AudioTrackPool`) o se renderice con FFmpeg (`compiler.py`), EL SISTEMA reproducirá y mezclará simultáneamente los clips de `video_track`, del carril `audio` y del carril `music` respetando sus tiempos, repetición en bucle (`loop`), volúmenes, `muted` y fades.

### 2. Pista de Imágenes superpuestas (`image_track`) y refuerzo de imágenes
- **RF-5:** EL SISTEMA añadirá el campo opcional `image_track: list[ImageOverlay]` en `Project` (por defecto `[]`, 100% retrocompatible con `project.json` existentes), donde cada `ImageOverlay` incluye:
  - `id` (`img1`, `img2`, …), `media_id` (referencia a un recurso `MediaType.IMAGE` importado en `project.media`),
  - `start` (`>= 0.0`) y `end` (`> start`),
  - `position` (presets de zona segura: `top_safe`, `center`, `bottom_safe`, `top_left`, `top_right`, `bottom_left`, `bottom_right` o `custom` con `x`, `y` normalizados en `[0.0, 1.0]`),
  - `scale` (ancho relativo al ancho del lienzo, p. ej. `0.05` a `1.0`, por defecto `0.35`, preservando siempre la relación de aspecto original de la imagen),
  - `opacity` (`0.0` a `1.0`, por defecto `1.0`).
- **RF-6:** EL SISTEMA expondrá operaciones CRUD completas para `image_track` (`add_image_overlay`, `update_image_overlay`, `remove_image_overlay`, `list_image_overlays`) en el núcleo (`editor.py`), servidor MCP (`server.py`), API REST (`/api/images`), CLI (`videdit image ...`) y `get_project_summary` (`image_overlay_count`), todas integradas con `undo`/`redo`.
- **RF-7:** CUANDO se renderice el video (`render_video`) o un fotograma de vista previa (`render_preview_frame`), EL SISTEMA compondrá cada `ImageOverlay` activo mediante filtros FFmpeg (`scale` preservando aspecto + `format=rgba,colorchannelmixer=aa=<opacity>` + `overlay=x=...:y=...:enable='between(t,start,end)'`), respetando transparencia PNG/WebP y dibujando las imágenes **debajo** de la capa ASS de textos y subtítulos para que los subtítulos permanezcan siempre legibles.
- **RF-8:** MIENTRAS se previsualice en la UI (`ui/`), EL SISTEMA mostrará el carril **Imágenes** en el timeline, permitirá inspeccionar/editar/eliminar cada bloque de `image_track`, y renderizará las imágenes activas en `#overlay-layer` (por debajo de textos y subtítulos y por encima del `<video>`) en su posición, escala y opacidad correspondientes.
- **RF-9:** EL SISTEMA garantizará el tipo MIME correcto (`image/webp`, `image/png`, `image/jpeg`) en `/api/media/{media_id}` en Windows (donde `mimetypes` no siempre reconoce `.webp`), asegurando que tanto imágenes secuenciales en `video_track` como overlays en `image_track` se carguen sin error en el navegador y en el Side Pane.

### 3. Documentación, empaquetado y versionado
- **RF-10:** EL SISTEMA actualizará `antigravity-plugin/skills/video-editor/SKILL.md` documentando `track="music"` y las herramientas de `image_track`, recompilará `src/videdit/ui_dist/index.html`, actualizará el plugin local y elevará la versión a `0.8.<DDMMAA>`.

## Requisitos no funcionales
- **Retrocompatibilidad estricta:** Proyectos `project.json` creados en versiones `0.1`–`0.7` deben abrirse y renderizarse sin migración manual (`track` por defecto `"audio"`, `image_track` por defecto `[]`).
- **Edición no destructiva:** Nunca modificar ni eliminar los archivos originales de audio o imagen del usuario.
- **Zonas seguras en Reels (9:16):** Los presets de posición de `ImageOverlay` respetarán los márgenes seguros de Instagram Reels (superior ≥ 12%, inferior ≥ 22%, derecho ≥ 14%).
- **Cero nuevas dependencias externas:** Se implementa con Pydantic v2, FFmpeg, FastAPI y TypeScript existentes.

## Casos límite
- `add_image_overlay` referenciando un `media_id` de tipo `video` o `audio` → rechazar con `ValidationError` claro en español indicando que requiere un recurso de tipo `image`.
- `ImageOverlay` con `end <= start`, `scale` fuera de `(0.05, 1.0]` u `opacity` fuera de `[0.0, 1.0]` → rechazar con error claro.
- Múltiples `ImageOverlay` solapados en el mismo segundo → se componen en el orden de la lista `image_track` (el último encima del anterior), siempre debajo de textos y subtítulos.
- Imagen PNG/WebP con canal alfa transparente → preservar transparencia real tanto en FFmpeg como en la vista previa HTML.
- Clip de música más largo que `total_duration` del video → FFmpeg recorta al final del video (`amix=duration=first`) y la UI detiene la reproducción al llegar a `total_duration`.

## Fuera de alcance
- Animaciones por keyframes (movimiento, zoom animado o rotación dinámica) sobre imágenes superpuestas.
- Drag & drop de archivos desde el explorador de Windows directamente al timeline (se importan vía MCP o CLI).

## Criterios de finalización
1. Modelo `AudioClip.track` (`"audio" | "music"`) e `ImageOverlay` (`project.image_track`) implementados con retrocompatibilidad verificada por tests unitarios.
2. CRUD completo de `image_track` y parámetro `track` en `audio_track` expuestos en `editor.py`, MCP, REST y CLI, con `undo`/`redo`.
3. Compilador FFmpeg componiendo `image_track` (con escala, posición en zonas seguras, opacidad y transparencia PNG/WebP) + `audio` + `music` + capa ASS, verificado con render MP4 real (`ffprobe`) y fotograma de prueba (`render_preview_frame`) inspeccionado visualmente.
4. UI recompilada con los carriles **Video**, **Audio**, **Música**, **Imágenes**, **Textos** y **Subtítulos**, vista previa en vivo de `image_track` y pruebas `npm test` + `pytest` en verde (0 warnings).
5. Plugin local actualizado, `VALIDATION.md`, `MEMORY.md` y `DEV_LOG.md` actualizados, y aprobación del usuario antes de commit/push y merge a `main`.

## Dudas abiertas
*(Todas resueltas con el usuario: 1) Sí, pista de imágenes superpuestas `image_track` además de imágenes secuenciales en `video_track`; 2) Sí, incluir opción `loop` en `AudioClip` para repetir música automáticamente hasta el final del video).*
