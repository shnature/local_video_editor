# Spec 001 — Fase 1: Núcleo y Render Básico

## Contexto y objetivo
Establecer los cimientos funcionales del editor de video local: un modelo de proyecto declarativo y validado (`project.json`), inspección e importación no destructiva de archivos multimedia con `ffprobe`, operaciones básicas sobre clips en la línea de tiempo (añadir, recortar, dividir, reordenar, eliminar y encuadrar), compilación a comandos de `ffmpeg` y exportación de un archivo `.mp4` reproducible para **YouTube (16:9)** e **Instagram Reels (9:16)** operado inicialmente mediante CLI. Sin este núcleo sólido y verificable, las fases posteriores (transiciones, textos/subtítulos, servidor MCP e interfaz visual) no tendrían una base estable.

## Usuarios / actores
- **Usuario personal (creador):** crea proyectos, inspecciona clips locales, realiza montajes básicos y exporta videos desde la terminal (`videdit`).
- **Google Antigravity (futuro consumidor directo en Fase 3):** reutilizará exactamente este mismo núcleo Python y el esquema `project.json` sin duplicar lógica.

## Historias de usuario
- **H1:** Como usuario, quiero crear un proyecto eligiendo el preset de YouTube (16:9) o Instagram Reels (9:16) para no tener que configurar resolución ni relación de aspecto manualmente.
- **H2:** Como usuario, quiero importar videos e imágenes locales al proyecto viendo su duración y dimensiones reales sin que mis archivos originales sean modificados ni duplicados en disco.
- **H3:** Como usuario, quiero añadir clips a la línea de tiempo, recortar su inicio/fin, dividir un clip en dos, reordenarlos, eliminarlos y elegir cómo se encuadran (`cover`, `fit`, `blur_bg`) para montar una secuencia simple.
- **H4:** Como usuario, quiero exportar el proyecto a un archivo `.mp4` estándar (H.264 + AAC) con resolución, fps y audio consistentes aunque mezcle clips de distintas resoluciones o sin pista de audio.

## Requisitos funcionales (criterios de aceptación en EARS)

### 1. Modelo de proyecto y presets (`project.json`)
- **RF-1:** CUANDO el usuario cree un nuevo proyecto con preset `youtube_1080p` o `instagram_reels`, EL SISTEMA generará un archivo `project.json` válido (`version: "1.0"`) con resolución `1920x1080` (YouTube) o `1080x1920` (Reels), `fps` configurable (`30` por defecto o `60`) y las secciones base (`settings`, `media`, `video_track`, `audio_track`, `text_track`, `subtitles`).
- **RF-2:** CUANDO el usuario cambie el preset de un proyecto existente, EL SISTEMA actualizará `settings` (`preset`, `width`, `height`, `fps`) preservando toda la `media` importada y los clips existentes en `video_track`.
- **RF-3:** SI se intenta cargar un `project.json` inexistente, malformado o con campos inválidos, ENTONCES EL SISTEMA devolverá un error descriptivo en español sin corromper el archivo en disco.
- **RF-4:** EL SISTEMA guardará las modificaciones de `project.json` de forma atómica (escribiendo a archivo temporal y reemplazando) para evitar corrupción ante interrupciones.

### 2. Inspección e importación de media (`ffprobe`)
- **RF-5:** CUANDO el usuario inspeccione un archivo multimedia soportado (video: `.mp4`, `.mov`, `.mkv`, `.webm`; imagen: `.png`, `.jpg`, `.jpeg`, `.webp`; audio: `.mp3`, `.wav`, `.m4a`), EL SISTEMA consultará `ffprobe` y devolverá sus metadatos estructurados (`type`, `duration`, `width`, `height`, `fps`, `has_audio`, `rotation`).
- **RF-6:** CUANDO el usuario importe un archivo multimedia al proyecto, EL SISTEMA registrará su referencia y metadatos en `project.json` bajo un `media_id` único sin modificar, mover ni copiar el archivo original. Si el archivo se encuentra dentro de la carpeta del proyecto (`project.json`), guardará su ruta **relativa**; si está fuera, guardará su ruta **absoluta** normalizada.
- **RF-7:** SI el usuario importa un archivo cuya ruta ya está registrada en `project.media`, ENTONCES EL SISTEMA reutilizará el `media_id` existente en lugar de crear un duplicado.
- **RF-8:** SI se intenta inspeccionar o importar un archivo inexistente, no soportado o ilegible por `ffprobe`, ENTONCES EL SISTEMA informará del error en español sin alterar `project.json`.

### 3. Edición básica de clips (`video_track`)
- **RF-9:** CUANDO el usuario añada un clip a `video_track` a partir de un `media_id` de tipo `video` o `image`, EL SISTEMA insertará el clip con un `id` único, rango `[source_in, source_out]` válido (por defecto `0.0` a `duration` en videos, o `3.0s` configurables en imágenes), `fit_mode` (`cover` por defecto, o `fit`/`blur_bg`), `volume` (`1.0` por defecto) y `muted` (`false` por defecto).
- **RF-10:** CUANDO el usuario recorte (*trim*) un clip indicando nuevos `source_in` y/o `source_out`, EL SISTEMA validará que `0 <= source_in < source_out` (y `<= media.duration` en videos) y actualizará el clip.
- **RF-11:** CUANDO el usuario divida (*split*) un clip en un tiempo relativo `at_seconds` estrictamente interior (`0 < at_seconds < duración_del_clip`), EL SISTEMA reemplazará el clip por dos clips contiguos que cubren exactamente el mismo rango de origen conservando `fit_mode`, `volume` y `muted`.
- **RF-12:** CUANDO el usuario mueva un clip a una nueva posición (índice `0..N-1`) o elimine un clip de `video_track`, EL SISTEMA actualizará el orden de `video_track` sin eliminar el asset de `media` ni el archivo original.
- **RF-13:** CUANDO el usuario consulte el resumen del proyecto, EL SISTEMA calculará y mostrará la duración total del timeline y el intervalo `[timeline_start, timeline_end]` de cada clip en orden.
- **RF-14:** SI una operación recibe un `media_id` o `clip_id` inexistente, un `media_id` de tipo `audio` para `video_track`, un rango inválido o un índice fuera de límites, ENTONCES EL SISTEMA rechazará la operación con un mensaje claro en español sin modificar `project.json`.

### 4. Compilación de FFmpeg y renderizado MP4
- **RF-15:** CUANDO el usuario renderice un proyecto con al menos un clip válido, EL SISTEMA compilará un grafo de filtros FFmpeg que normaliza cada clip a la resolución del proyecto, `fps` constante, `setsar=1`, formato de píxel `yuv420p`, orientación corregida y encuadre según su `fit_mode`:
  - `cover`: escala manteniendo proporción para cubrir el lienzo y recorta centrado.
  - `fit`: escala manteniendo proporción para encajar dentro del lienzo y rellena con fondo negro.
  - `blur_bg`: coloca de fondo el mismo clip escalado en `cover` con desenfoque gaussiano y superpone encima el clip en modo `fit`.
- **RF-16:** CUANDO el proyecto combine clips con audio, clips de video mudos o imágenes estáticas (o clips con `muted=true`), EL SISTEMA normalizará todas las pistas de audio a 48 kHz estéreo, aplicará el factor `volume` (o silencio si `muted=true`) y generará audio silencioso sintético para clips sin pista de audio antes de concatenar.
- **RF-17:** CUANDO el render finalice correctamente, EL SISTEMA generará un archivo `.mp4` codificado con `libx264` + `aac` y `+faststart`, respetando el perfil de calidad elegido (`draft`, `standard` por defecto, `high`) sin alterar ningún archivo de entrada.
- **RF-18:** SI el proyecto no tiene clips, falta algún archivo de media en disco, o `ffmpeg`/`ffprobe` no están disponibles, ENTONCES EL SISTEMA abortará antes de invocar un render corrupto y mostrará un error claro en español.

### 5. Interfaz CLI (`videdit`)
- **RF-19:** EL SISTEMA expondrá un comando `videdit` con subcomandos para ejecutar todas las operaciones de la Fase 1: `init`, `preset`, `inspect`, `media add`, `media list`, `clip add`, `clip trim`, `clip split`, `clip move`, `clip remove`, `clip update`, `summary` y `render`.

## Requisitos no funcionales
- **Plataforma y entorno:** Windows 10/11 con Python 3.11+ (entorno actual: Python 3.14.3) y binarios locales `ffmpeg` / `ffprobe`.
- **Seguridad con rutas en Windows:** Uso exclusivo de `pathlib.Path` y listas de argumentos en `subprocess.run(..., shell=False)` para soportar rutas con espacios y acentos sin fallos.
- **Idioma:** Mensajes de CLI, errores de usuario y documentación en español; código, esquema JSON y nombres de tests en inglés.
- **Edición no destructiva:** Ninguna operación debe modificar ni borrar archivos de media originales.
- **Simplicidad:** Dependencias mínimas (`pydantic` v2; CLI con `argparse` estándar o `typer` ligero; pruebas con `pytest`).

## Casos límite
- Proyecto vacío (`video_track = []`) al ejecutar `render` o `summary`.
- Archivo de media borrado o movido en disco después de haber sido importado.
- Mezcla en el mismo timeline de: video horizontal 16:9, video vertical 9:16, video con metadato de rotación (90°/270°), video sin pista de audio e imagen estática (`.png`/`.jpg`).
- Recorte (`trim`) con valores negativos, `source_in >= source_out` o `source_out > media.duration`.
- División (`split`) en los extremos (`at_seconds <= 0` o `at_seconds >= duración_clip`).
- Rutas con espacios, paréntesis o tildes en Windows (p. ej. `a:\Desarrollo de software\VideoEditor\...`).
- Salida de render apuntando a una carpeta que aún no existe (debe crearse o validarse) o coincidiendo con un archivo de entrada (debe rechazarse para preservar la edición no destructiva).
- `ffmpeg` o `ffprobe` ausentes en `PATH` o configurados mediante variable de entorno (`FFMPEG_PATH` / `FFPROBE_PATH`).
- `project.json` corrupto o editado a mano con tipos incorrectos.

## Fuera de alcance
- Transiciones entre clips (`xfade` / `acrossfade`), fades de entrada/salida y pista auxiliar `audio_track` (Fase 2).
- Textos en pantalla (`text_track`), subtítulos (`.srt` / `.ass`) y extracción de fotogramas de previsualización (Fase 2).
- Aceleración por hardware GPU (`h264_nvenc`, `h264_qsv`, `h264_amf`); en Fase 1 se usa `libx264` por portabilidad y estabilidad.
- Historial `undo`/`redo`, servidor MCP y Skill de Google Antigravity (Fase 3).
- Interfaz gráfica web y MCP App para el Side Pane (Fase 4).

## Criterios de finalización
1. Todos los requisitos funcionales (**RF-1** a **RF-19**) cuentan con pruebas unitarias automatizadas en `tests/` pasando en verde con `pytest`.
2. Existen pruebas de integración multimedia que generan clips sintéticos con `ffmpeg` (con audio, sin audio, imagen estática y distintas orientaciones) y verifican con `ffprobe` que los `.mp4` renderizados en **YouTube (16:9)** y **Reels (9:16)** cumplen resolución, `fps`, codecs (`h264`/`aac`), presencia de audio y duración esperada (tolerancia `±0.1s`).
3. Demo manual ejecutada de principio a fin mediante la CLI `videdit` (crear proyecto → importar media → añadir/recortar/dividir/reordenar clips → ver resumen → renderizar `.mp4` reproducible).
4. Registro de validación guardado en `specs/001_fase1_nucleo_y_render_basico/` y actualizados `MEMORY.md` y `DEV_LOG.md`.

## Dudas abiertas
*(Todas resueltas el 2026-12-26)*
- **Binarios `ffmpeg` y `ffprobe`:** Resuelto — instalar `ffmpeg`/`ffprobe` en el sistema (`winget install Gyan.FFmpeg`) y mantener soporte opcional por variables de entorno (`FFMPEG_PATH` / `FFPROBE_PATH`).
- **Rutas de media en `project.json`:** Resuelto — guardar ruta **relativa** al directorio de `project.json` si el archivo está dentro de la carpeta del proyecto, y ruta **absoluta** si está fuera (comparando rutas resueltas para evitar duplicados en RF-7).
- **Entorno Python:** Resuelto — usar `uv` para gestionar entorno virtual y dependencias.
