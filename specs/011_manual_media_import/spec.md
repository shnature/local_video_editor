# Spec 011 — Importación manual de medios y subtítulos desde la interfaz

## Contexto y objetivo
Actualmente la interfaz ligera (`ui/`) solo permite editar elementos que ya fueron importados previamente mediante herramientas MCP de Antigravity o la CLI (`videdit`). El usuario no puede importar manualmente desde el editor nuevos archivos de **video, audio, música, imágenes o subtítulos (`.srt`)**, ni reutilizar archivos ya presentes en `project.media` para insertarlos en la línea de tiempo.

Esta spec incorpora un flujo completo, no destructivo y local de importación manual y una pestaña de biblioteca **Medios** en el inspector, funcionando tanto en el navegador local (`videdit ui`) como en el Side Pane de Antigravity (MCP App), sin añadir nuevas dependencias externas.

## Usuarios / actores
- **Usuario creador de contenido** que desea cargar directamente desde su equipo videos, pistas de voz/efectos, música de fondo, imágenes (superpuestas o como clip de video) y archivos `.srt` de subtítulos desde la interfaz visual.
- **Agente Antigravity**, que sigue viendo todo el inventario reflejado en `project.json` en tiempo real.

## Historias de usuario
- **H1:** Como creador quiero pulsar un botón `+ Importar` en la barra superior o `+` en cada carril del timeline (Video, Audio, Música, Imágenes, Subtítulos) para añadir nuevos archivos locales directamente al proyecto y a la pista deseada.
- **H2:** Como creador quiero poder elegir archivos con el selector nativo del sistema (referenciando su ruta local sin duplicar videos pesados) y también contar con selección/subida directa de archivo (copiando de forma no destructiva a `media/` junto al proyecto) o ruta local manual como respaldo.
- **H3:** Como creador quiero elegir, al importar una imagen, si se añade como **Imagen superpuesta** (`image_track`) o como **Clip de video** (`video_track`), y al importar un `.srt`, si debe **Reemplazar** los subtítulos actuales o **Añadir** a los existentes.
- **H4:** Como creador quiero ver en una pestaña **Medios** del inspector todos los archivos importados en el proyecto para volver a añadir cualquiera de ellos a la línea de tiempo en la posición actual del cabezal con un clic.

## Requisitos funcionales (criterios de aceptación en EARS)
- **RF-1 (Puntos de entrada en la UI):** EL SISTEMA ofrecerá:
  - Un botón `+ Importar` en la barra superior que abre el modal de importación.
  - Botones rápidos `+` en las etiquetas de los carriles **Video**, **Audio**, **Música**, **Imágenes** y **Subtítulos** que abren el modal preconfigurado para ese tipo de pista.
  - Una pestaña **Medios (N)** en el inspector junto a `Propiedades` y `Subtítulos (N)`.
- **RF-2 (Métodos de selección de archivo sin duplicación innecesaria):** CUANDO el usuario abra el modal de importación, EL SISTEMA ofrecerá:
  - **Examinar en equipo (selector nativo del sistema):** abre el diálogo nativo de Windows/OS en el servidor local para obtener la ruta real del archivo en disco sin copiarlo ni duplicar videos grandes.
  - **Ruta local manual:** campo de texto donde pegar/editar la ruta local del archivo (se rellena automáticamente al usar el selector nativo).
  - **Subir archivo desde navegador (`<input type="file">`):** respaldo compatible en cualquier navegador o entorno restringido; guarda el archivo de forma segura en `<carpeta_del_proyecto>/imported_media/` sin sobrescribir archivos existentes ni alterar el original.
- **RF-3 (Importación de Video):** CUANDO se importe un archivo de video (`.mp4`, `.mov`, `.mkv`, `.webm`), EL SISTEMA lo validará con `ffprobe` (`import_media`), lo registrará en `project.media` (reutilizando `media_id` si la ruta ya existe) y, si está activada la opción «Añadir a la línea de tiempo», añadirá el clip al final de `video_track`.
- **RF-4 (Importación de Audio y Música):** CUANDO se importe un archivo de audio (`.mp3`, `.wav`, `.m4a`, `.aac`, `.ogg`, `.flac`), EL SISTEMA lo registrará en `project.media` y, si está activada la opción «Añadir a la línea de tiempo», lo añadirá a `audio_track` en `start_at = playhead` con `track = "audio"` (volumen `1.0`, `loop = false`) o `track = "music"` (volumen `0.2`, opción `loop` configurable), según el carril elegido.
- **RF-5 (Importación de Imágenes con destino elegible):** CUANDO se importe una imagen (`.png`, `.jpg`, `.jpeg`, `.webp`), EL SISTEMA permitirá elegir el destino:
  - **Imagen superpuesta (`image_track`):** se inserta en `[playhead, playhead + 3.0s]` (posición `center`, escala `0.35`, opacidad `1.0`).
  - **Clip en pista de Video (`video_track`):** se añade como clip de imagen con duración configurable (por defecto `3.0s`).
  - **Solo biblioteca (`project.media`):** importa sin insertar todavía en el timeline.
- **RF-6 (Importación de Subtítulos `.srt`):** CUANDO se importe un archivo `.srt` (por ruta local, selector nativo o contenido subido), EL SISTEMA permitirá elegir el modo **Reemplazar** (`append = false`) o **Añadir** (`append = true`), validando el formato SRT con `parse_srt` y actualizando `project.subtitles.items` en una operación reversible (`undo/redo`).
- **RF-7 (Pestaña Biblioteca de «Medios» en Inspector):** MIENTRAS haya un proyecto abierto, la pestaña **Medios (N)** listará cada recurso de `project.media` mostrando miniatura/icono, `media_id`, nombre de archivo, tipo y duración, con acciones directas para añadirlo a la línea de tiempo en el cabezal (`+ Video`, `+ Audio`, `+ Música`, `+ Imagen` según compatibilidad del tipo).
- **RF-8 (Validación de errores y atomicidad):** SI el archivo no existe, tiene extensión/formato incompatible con la pista elegida o el `.srt` es inválido, ENTONCES EL SISTEMA devolverá HTTP 400 con mensaje claro en español, no modificará `project.json` y mostrará el error en la UI.
- **RF-9 (Sincronización e historial):** CUANDO cualquier importación modifique el proyecto, EL SISTEMA registrará el cambio en el historial `undo/redo`, guardará `project.json` atómicamente y notificará vía WebSocket `/ws` a todas las instancias abiertas.

## Requisitos no funcionales
- **Sin nuevas dependencias externas:** La subida de archivos binarios/SRT desde el navegador debe procesarse con las capacidades nativas de FastAPI/Starlette (`Request.stream()` / `Request.body()`) sin exigir `python-multipart` ni librerías pesadas; el selector nativo en Windows debe funcionar usando la biblioteca estándar de Python (`tkinter.filedialog` o PowerShell fallback sin bloquear el event loop).
- **Edición estrictamente no destructiva:** Nunca modificar, mover ni eliminar archivos originales del usuario.
- **Compatibilidad:** Funciona en navegador local (`videdit ui`) y en MCP App Side Pane de Antigravity (usando `mediaBaseUrl` para endpoints HTTP de importación/subida cuando sea necesario).
- **Idioma:** Todos los textos de UI, filtros de diálogo y errores en español.

## Casos límite
- Cancelar el diálogo nativo del sistema: devuelve respuesta `{ "cancelled": true }` sin error ni toast de fallo.
- Entorno headless / sin interfaz gráfica al pulsar «Examinar en equipo»: devuelve un aviso claro sugiriendo usar el selector de subida de archivo o pegar la ruta local.
- Subir dos archivos distintos con el mismo nombre (ej. `clip.mp4`): generar nombre único (`clip_1.mp4`) dentro de `imported_media/` para no sobrescribir el anterior.
- Importar una ruta local que ya existe en `project.media`: reutilizar el `media_id` existente sin duplicar la entrada en `project.media`, añadiendo el clip/overlay solicitado.
- Seleccionar un archivo de audio en el modo «Video» (o un video en «Subtítulos .srt»): rechazar con mensaje claro antes de alterar el proyecto.
- Archivo `.srt` vacío o con codificación UTF-8 con BOM / CRLF: manejado correctamente por `parse_srt`.

## Fuera de alcance
- Importación múltiple por lotes arrastrando carpetas enteras desde el explorador del sistema operativo (drag & drop de archivos múltiples).
- Descarga de medios desde URLs externas (YouTube, stock en la nube, etc.).
- Eliminación física de archivos del disco al borrar clips o medios.

## Criterios de finalización
- Endpoints REST implementados y probados con `pytest`: importación por ruta local (`POST /api/media/import`), subida binaria sin `python-multipart` (`POST /api/media/upload`), importación `.srt` por ruta o texto (`POST /api/subtitles/import`), y selector nativo (`POST /api/system/pick-file` con manejo de cancelación/headless).
- Tests unitarios en Node (`node --test`) validando la lógica pura de importación/compatibilidad de pistas en la UI.
- Suite completa Python (`uv run --no-sync pytest`) y build single-file UI (`npm --prefix ui run build`) en verde sin errores de TypeScript.
- Versión actualizada a `0.11.281226` en `pyproject.toml`, `src/videdit/__init__.py`, `ui/package.json` y `ui/src/bridge.ts`.
- Documentación de validación en `specs/011_manual_media_import/VALIDATION.md`, `DEV_LOG.md` y `MEMORY.md`.

## Dudas abiertas
- Ninguna (alcance y opciones confirmados con el usuario).
