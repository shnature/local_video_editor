# Spec 002 — Fase 2: Transiciones, Audio Auxiliar, Textos, Subtítulos y Previews

## Contexto y objetivo
Ampliar el núcleo de la Fase 1 (`v0.1.261226`) con las funciones creativas esenciales para producir videos listos para publicar en **YouTube (16:9)** e **Instagram Reels (9:16)**: transiciones suaves entre clips (`xfade`/`acrossfade`), fades de entrada/salida, pista de audio secundaria para música de fondo o narración (`audio_track`), overlays de texto con respeto a zonas seguras (`text_track`), gestión completa de subtítulos (`.srt` y quemado mediante `.ass`) y extracción de fotogramas de verificación (`render_preview_frame`) para validar visualmente el resultado antes del render final. Esta spec corresponde a la versión `0.2.<DDMMAA>` y se desarrolla en la rama `spec/002-fase2-transiciones-textos-subtitulos`.

## Usuarios / actores
- **Usuario personal (creador):** añade transiciones, música de fondo, títulos y subtítulos desde la CLI `videdit`, y extrae fotogramas de comprobación antes de exportar.
- **Google Antigravity (consumidor en Fase 3):** utilizará estas mismas funciones del núcleo (especialmente subtítulos, textos con zonas seguras y `render_preview_frame`) para montar y autoverificar videos de forma visual.

## Historias de usuario
- **H1:** Como usuario, quiero añadir transiciones sencillas (`crossfade`, `fade_black`, `slide`, `wipe`) entre clips y fades de entrada/salida para que los cortes no sean bruscos y la duración total del timeline se calcule correctamente.
- **H2:** Como usuario, quiero añadir música de fondo o una pista de narración en una pista de audio secundaria regulando volumen, punto de inicio y fades sin alterar los archivos originales.
- **H3:** Como usuario, quiero colocar títulos y rótulos de texto en pantalla usando posiciones seguras (especialmente en Reels 9:16) para que no se solapen con los botones de la plataforma.
- **H4:** Como usuario, quiero importar/exportar archivos `.srt`, editar bloques de subtítulos y elegir entre estilo clásico de YouTube o estilo destacado de Reels, quemándolos limpiamente en el MP4 mediante `.ass`.
- **H5:** Como usuario, quiero extraer fotogramas de prueba en segundos concretos del timeline (con encuadre, textos y subtítulos aplicados) para comprobar visualmente que todo es legible antes de lanzar el render completo.

## Requisitos funcionales (criterios de aceptación en EARS)

### 1. Transiciones y cálculo de timeline con solapamiento
- **RF-1:** CUANDO el usuario configure una transición saliente (`transition_out`) en un clip de `video_track` (tipos soportados: `crossfade`, `fade_black`, `slide_left`, `slide_right`, `wipe_left`, `wipe_right`, duración `0.1s`–`2.0s`, por defecto `0.4s`), EL SISTEMA validará que exista un clip siguiente y que ninguna transición solape más allá de la duración disponible de los clips adyacentes (`trans_in + trans_out < clip.duration`).
- **RF-2:** CUANDO el usuario elimine una transición (`remove_transition`), EL SISTEMA pondrá `transition_out = None` en el clip indicado y recalculará los tiempos del timeline.
- **RF-3:** MIENTRAS existan transiciones activas en `video_track`, EL SISTEMA calculará `timeline_start`, `timeline_end` y `total_duration` descontando el solapamiento (`transition.duration`) en cada empalme, de modo que textos, subtítulos y audio secundario se sincronicen con el tiempo real del video exportado.
- **RF-4:** SI al eliminar, recortar, dividir o mover clips una transición existente deja de ser válida (p. ej., queda en el último clip o viola `trans_in + trans_out < clip.duration`), ENTONCES EL SISTEMA la limpiará automáticamente (`transition_out = None`) y devolverá avisos claros en español informando al usuario qué transiciones fueron retiradas.
- **RF-5:** CUANDO el usuario configure `fade_in` o `fade_out` (`>= 0.0`) en un `VideoClip`, EL SISTEMA validará que `fade_in + fade_out <= clip.duration` y aplicará suavizado de video y audio en el renderizado.

### 2. Pista de audio secundaria (`audio_track`)
- **RF-6:** CUANDO el usuario añada un clip a `audio_track` desde un recurso de tipo `audio` (o `video` con `has_audio=True`), EL SISTEMA validará `start_at >= 0`, `0 <= source_in < source_out <= media.duration`, `volume` (`0.0`–`2.0`), `fade_in`/`fade_out` válidos y registrará el `AudioClip` con un `id` único (`a1`, `a2`, ...).
- **RF-7:** CUANDO el usuario actualice o elimine un clip de `audio_track`, EL SISTEMA modificará o retirará únicamente esa entrada sin afectar `media` ni el archivo original.
- **RF-8:** CUANDO se renderice un proyecto con clips activos en `audio_track`, EL SISTEMA posicionará cada clip en su `start_at` (`adelay`), aplicará volumen y fades (`afade`), lo mezclará con el audio de `video_track` (`amix` sin normalización destructiva) y recortará el audio resultante a la duración exacta del video final.

### 3. Textos en pantalla (`text_track`) y zonas seguras
- **RF-9:** CUANDO el usuario añada un texto a `text_track`, EL SISTEMA validará texto no vacío, `0 <= start < end`, posición (`top_safe`, `center`, `bottom_safe`, `lower_third` o coordenadas relativas `x`/`y` en `[0.0, 1.0]`) y estilo (`font` por defecto `Segoe UI`, con catálogo de fuentes disponibles y soporte para fuentes personalizadas `.ttf`/`.otf` en carpeta `fonts/`, `size`, `color`, `outline_color`, `outline_width`, `bg_color`, `bold`), asignándole un `id` único (`t1`, `t2`, ...).
- **RF-10:** CUANDO el usuario actualice o elimine un texto de `text_track`, EL SISTEMA validará los cambios y actualizará el proyecto.
- **RF-11:** MIENTRAS el preset sea `instagram_reels` (9:16), EL SISTEMA aplicará márgenes de **zona segura** (margen superior ≥ 12%, margen inferior ≥ 22% y margen derecho ≥ 14%) en los presets de posición y subtítulos para evitar solapamientos con los botones y descripción de Instagram.

### 4. Subtítulos (`.srt` y generación `.ass`)
- **RF-12:** CUANDO el usuario importe un archivo `.srt` válido (`import_srt`), EL SISTEMA parseará los bloques (soportando UTF-8 con o sin BOM y saltos de línea CRLF/LF), validará sus tiempos (`0 <= start < end`) y los cargará en `project.subtitles.items` (reemplazando o añadiendo según opción).
- **RF-13:** CUANDO el usuario exporte subtítulos (`export_srt`), EL SISTEMA generará un archivo `.srt` estándar ordenado cronológicamente con formato `HH:MM:SS,mmm --> HH:MM:SS,mmm`.
- **RF-14:** CUANDO el usuario añada, edite, elimine o reemplace bloques de subtítulos o cambie el estilo global (`youtube_classic` o `reels_bold`, `burn_in: true/false`), EL SISTEMA validará los rangos de tiempo y persistirá los cambios en `project.subtitles`.
- **RF-15:** CUANDO un proyecto tenga textos en `text_track` y/o subtítulos con `burn_in=True`, EL SISTEMA generará un archivo temporal **`.ass`** (UTF-8, `PlayResX`/`PlayResY` iguales al proyecto) y lo aplicará en FFmpeg mediante el filtro `ass=...` con escapado seguro de rutas Windows (incluyendo letras de unidad `C:`/`A:`, barras invertidas y espacios).

### 5. Compilación FFmpeg ampliada y fotogramas de verificación
- **RF-16:** CUANDO `video_track` contenga transiciones `transition_out`, EL SISTEMA compilará una cadena secuencial de filtros `xfade` (video) y `acrossfade` (audio) con offsets exactos acumulados en lugar de un `concat` simple, preservando `yuv420p`, `fps` constante y sincronización de audio.
- **RF-17:** CUANDO el usuario solicite un fotograma de verificación (`render_preview_frame`) en un instante `at_seconds` (`0 <= at_seconds <= total_duration`), EL SISTEMA renderizará una imagen `.png` (o `.jpg`) del proyecto en ese timestamp exacto incluyendo encuadre, transiciones activas, textos y subtítulos quemados.
- **RF-18:** SI `at_seconds` está fuera del rango `[0, total_duration]` o el proyecto no tiene clips, ENTONCES EL SISTEMA devolverá un error claro en español.

### 6. Compatibilidad y CLI
- **RF-19:** EL SISTEMA cargará sin errores cualquier `project.json` generado en la Fase 1 (`v0.1.261226`), aplicando valores por defecto para los campos nuevos.
- **RF-20:** EL SISTEMA ampliará la CLI `videdit` en español con los subcomandos `transition` (`set`, `remove`), `audio` (`add`, `update`, `remove`, `list`), `text` (`add`, `update`, `remove`, `list`), `subtitle` (`import`, `export`, `add`, `update`, `remove`, `style`, `list`) y `preview`.

## Requisitos no funcionales
- **Compatibilidad Windows + FFmpeg/libass:** Las rutas temporales `.ass` deben escaparse correctamente para el parser de filtros de FFmpeg en Windows (probado en rutas con espacios y letras de unidad).
- **Limpieza de temporales:** Los archivos `.ass` generados durante `render_project` o `render_preview_frame` deben eliminarse automáticamente en bloques `finally` (sin dejar basura en disco).
- **Edición no destructiva:** Ningún archivo de media original ni `.srt` importado debe modificarse.
- **Rendimiento:** `render_preview_frame` debe extraer un solo fotograma rápidamente sin codificar el video completo.
- **Versionado:** Actualizar `pyproject.toml` y `src/videdit/__init__.py` a `0.2.<DDMMAA>` al implementar esta spec.

## Casos límite
- Proyecto de Fase 1 con `subtitles.items = []`, `audio_track = []`, `text_track = []` y `transition_out = None`.
- Encadenar 3 o más clips con distintas transiciones consecutivas (verificando offset acumulado en `xfade` y duración total exacta).
- Transición cuya duración iguala o supera la duración del clip actual o del siguiente, o clip central con `trans_in + trans_out >= clip.duration`.
- Audio de fondo más largo que el video final (debe recortarse a `total_duration`) o más corto que el video (no debe cortar el video antes de tiempo).
- Textos o subtítulos con caracteres especiales de ASS (`\`, `{`, `}`, saltos de línea `\n`, tildes, `ñ`, signos `¿¡`, comillas).
- Archivo `.srt` con BOM UTF-8, líneas en blanco extras, numeración no correlativa o marcas de tiempo malformadas (estas últimas deben reportar error claro indicando el bloque).
- `render_preview_frame` en `t = 0.0`, en medio de una transición `xfade`, y en el límite final (`t = total_duration` ajustado ligeramente hacia el último frame disponible para no fallar por EOF).
- Fuentes de sistema estándar disponibles en Windows (`Arial`, `Segoe UI`, `Impact` / fallback `Arial`) para que `libass` renderice sin fallos en cualquier PC Windows sin fuentes instaladas aparte.

## Fuera de alcance
- Animaciones por keyframes en textos o subtítulos tipo karaoke palabra por palabra (evaluar en Post-MVP).
- *Audio ducking* automático inteligente (sidechain compress) — en Fase 2 se usa control explícito de `volume` + `fade_in`/`fade_out`.
- Transcripción automática de voz a subtítulos (`faster-whisper`, Fase 5).
- Servidor MCP, `undo`/`redo` interactivo y Skill de Antigravity (Fase 3).
- Interfaz gráfica web y MCP App (Fase 4).

## Criterios de finalización
1. Todos los requisitos funcionales (**RF-1** a **RF-20**) cubiertos con pruebas unitarias en verde (`uv run pytest -v`, 0 warnings).
2. Pruebas de integración multimedia reales con `ffmpeg`/`ffprobe` verificando:
   - Render con múltiples clips y transiciones `xfade`/`acrossfade` con duración final exactamente igual a `suma(clips) - suma(transiciones)` (`±0.15s`).
   - Mezcla de `video_track` + `audio_track` con `start_at`, `volume` y fades sin alterar la duración final del video.
   - Render y extracción de fotogramas (`render_preview_frame`) en **16:9** y **9:16** con textos y subtítulos `.ass` (incluyendo caracteres en español y rutas con espacios en Windows).
3. Verificación visual de fotogramas reales generados (`render_preview_frame`) tanto en 16:9 (`youtube_classic`) como en 9:16 (`reels_bold` + `top_safe` / `bottom_safe`) para confirmar legibilidad y respeto a zonas seguras.
4. Registro de validación en `specs/002_fase2_transiciones_textos_subtitulos/VALIDATION.md`, actualización de `MEMORY.md`, `DEV_LOG.md`, versión `0.2.<DDMMAA>` y aprobación del usuario antes de commits y merge a `main`.

## Dudas abiertas
*(Todas resueltas el 2026-12-26)*
- **Fuentes por defecto en Windows:** Resuelto — usar `Segoe UI` por defecto en `youtube_classic` y `reels_bold` (negrita), ofreciendo además un catálogo amplio de fuentes disponibles (Windows + carpeta opcional `fonts/` con `.ttf`/`.otf` cargada vía `fontsdir` en `libass`) y comando para listarlas.
- **Comportamiento al modificar clips con transición:** Resuelto — limpiar automáticamente cualquier transición que pase a ser inválida al recortar, dividir, mover o eliminar clips, devolviendo avisos claros al usuario.
