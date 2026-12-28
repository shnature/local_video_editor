# PLAN — Spec 011: Importación manual de medios y subtítulos desde la interfaz

## 1. Modelos y operaciones core (`src/videdit/models/presets.py`, `src/videdit/core/editor.py`)
- **`src/videdit/models/presets.py`:**
  - Ampliar `SUPPORTED_EXTENSIONS` de audio con `.aac`, `.ogg` y `.flac` (además de `.mp3`, `.wav`, `.m4a`).
- **`src/videdit/core/editor.py`:**
  - Extraer `import_srt_content(project: Project, content: str, append: bool = False) -> list[SubtitleItem]` usando `parse_srt(content)`, y hacer que `import_srt(project, srt_path, append)` delegue en `import_srt_content`. Esto permite importar `.srt` tanto desde ruta local como desde texto subido desde el navegador de forma atómica y reversible (`undo/redo`).

## 2. Selector nativo de archivos sin dependencias externas (`src/videdit/server/file_picker.py`)
- Crear `src/videdit/server/file_picker.py` con `pick_local_file(kind: str) -> str | None`:
  - `kind`: `"video" | "audio" | "music" | "image" | "subtitle" | "any"`.
  - Ejecuta un subproceso ligero aislado (`sys.executable -c ...` usando `tkinter.filedialog.askopenfilename` con `-topmost` en primer plano) para evitar conflictos de hilos de Tk dentro de Uvicorn/FastAPI; en Windows, si `tkinter` no está disponible, usa respaldo PowerShell con `System.Windows.Forms.OpenFileDialog`.
  - Filtros de archivo en español según `kind` (p. ej. `"Videos (*.mp4;*.mov;*.mkv;*.webm)"`, `"Audio y música (*.mp3;*.wav;*.m4a;*.aac;*.ogg;*.flac)"`, `"Imágenes (*.png;*.jpg;*.jpeg;*.webp)"`, `"Subtítulos (*.srt)"`).
  - Devuelve `None` si el usuario cancela el diálogo, o lanza `VidEditError` con mensaje claro en español si el entorno no dispone de GUI (headless).

## 3. Endpoints REST de importación y subida (`src/videdit/server/app.py`)
- **Helper interno `_add_media_to_target(proj, media_id, asset, target, ...)`:**
  - `target`: `"library" | "video" | "audio" | "music" | "image"`.
  - Valida compatibilidad (`MediaType.AUDIO` no puede ir a `video`/`image`; `MediaType.VIDEO` no puede ir a `audio`/`music`/`image`; `MediaType.IMAGE` puede ir a `image`, `video` o `library`).
  - Si `target == "video"`: llama a `add_clip(proj, media_id, duration=image_duration si es imagen)`.
  - Si `target in ("audio", "music")`: llama a `add_audio_clip(proj, media_id, track=..., start_at=start_at, volume=volume, loop=loop)`.
  - Si `target == "image"`: llama a `add_image_overlay(proj, media_id, start=start_at, end=start_at + duration, ...)`.
- **Helper `_save_uploaded_bytes(project_path, filename, chunks)`:**
  - Sanitiza el nombre de archivo (`Path(filename).name`), crea `<carpeta_proyecto>/imported_media/` si no existe y genera nombre único (`nombre_1.ext`, etc.) si ya existe un archivo con ese nombre para garantizar no destructividad.
  - Si la validación `ffprobe` falla tras escribir, borra el archivo temporal recién subido antes de propagar el error (no deja basura en disco).
- **Nuevos endpoints en `src/videdit/server/app.py`:**
  - `POST /api/system/pick-file` (`PickFilePayload(kind: str = "any")`): ejecuta `asyncio.to_thread(pick_local_file, body.kind)` y devuelve `{"ok": true, "cancelled": false, "path": "..."}` o `{"ok": true, "cancelled": true, "path": null}`.
  - `POST /api/media/import` (`ImportMediaPayload`): recibe `file_path`, `target`, `start_at`, `duration`, `volume`, `loop`; ejecuta `import_media` + `_add_media_to_target` dentro de `session.mutate(...)` (un único paso atómico en `undo/redo`) y devuelve el `EditorStatePayload` actualizado + `media_id` y `created`.
  - `POST /api/media/upload`: recibe cuerpo binario en streaming (`request.stream()`, sin requerir `python-multipart`) con parámetros query `filename`, `target`, `start_at`, `duration`, `volume`, `loop`; guarda en `imported_media/`, ejecuta `import_media` + `_add_media_to_target` en `session.mutate(...)` y devuelve el `EditorStatePayload` actualizado.
  - `POST /api/subtitles/import` (`ImportSrtPayload`): acepta `file_path` (ruta local) o `content` (texto `.srt` leído por el navegador) + `append: bool = False`; ejecuta `import_srt` / `import_srt_content` dentro de `session.mutate(...)` y devuelve el `EditorStatePayload` actualizado + `imported_count`.
- **MIME fallback (`src/videdit/server/streaming.py`):** asegurar tipos MIME para `.aac`, `.ogg` y `.flac` además de `.webp`.

## 4. Lógica pura y puente UI (`ui/src/media_import.ts`, `ui/src/media_import.test.ts`, `ui/src/bridge.ts`)
- **`ui/src/media_import.ts` (puro, testeable en Node):**
  - Tipos `ImportTarget = "video" | "audio" | "music" | "image" | "subtitle" | "library"`.
  - `getAcceptFilter(target)`: cadena `accept` para `<input type="file">`.
  - `getAllowedTargetsForMediaType(type: MediaAsset["type"])`: devuelve las acciones válidas para cada elemento de la biblioteca (`video` → `["video"]`; `image` → `["image", "video"]`; `audio` → `["audio", "music"]`).
  - `validateExtensionForTarget(filename: string, target: ImportTarget)`: validación rápida previa en UI con mensaje descriptivo en español.
  - `defaultImportOptions(target: ImportTarget)`: valores iniciales (`volume: 0.2` y `loop: true` para `music`; `volume: 1.0` y `loop: false` para `audio`; `duration: 3.0` para `image`; `append: false` para `subtitle`).
- **`ui/src/media_import.test.ts`:** pruebas unitarias en Node cubriendo filtros `accept`, compatibilidad de extensiones/pistas y opciones por defecto.
- **`ui/src/bridge.ts`:**
  - Actualizar versión a `0.11.281226`.
  - Añadir métodos compatibles tanto en modo navegador local como en modo MCP App (usando `this.mediaBaseUrl` para endpoints HTTP de picker/subida/importación y sincronizando estado tras cada mutación):
    - `pickLocalFile(kind)`
    - `importMediaByPath(payload)`
    - `uploadMediaFile(file: File, opts)`
    - `importSrt(payload: { file_path?: string; content?: string; append: boolean })`
    - `addClipFromMedia(mediaId, opts)`
    - `addAudioFromMedia(mediaId, opts)`
    - `addImageFromMedia(mediaId, opts)`

## 5. Interfaz visual (`ui/src/main.ts` y `ui/src/styles.css`)
- **Barra superior y carriles del timeline:**
  - Botón `+ Importar` en la topbar.
  - Botón mini `+` integrado en la etiqueta `.track-label` de **Video**, **Audio**, **Música**, **Imágenes** y **Subtítulos** que abre el modal preseleccionado para ese carril.
- **Modal de Importación (`importModalOpen`):**
  - Selector de tipo/destino: **Video**, **Audio (voz/efectos)**, **Música**, **Imagen superpuesta**, **Imagen como clip de Video**, **Subtítulos (.srt)** o **Solo biblioteca**.
  - Sección **Desde equipo (sin copiar):** botón `📁 Examinar en equipo…` (llama a `pickLocalFile`) + input de ruta local editable.
  - Sección **O subir archivo:** botón/input `<input type="file">` (lee texto directamente si es `.srt`, o sube binario a `/api/media/upload` si es media).
  - Opciones contextuales según destino:
    - Para **Audio / Música**: volumen, `loop` (activado por defecto en Música), inicio en timeline (`playhead` por defecto).
    - Para **Imágenes**: duración inicial (`3.0s`) e inicio (`playhead` si es superpuesta).
    - Para **Subtítulos `.srt`**: radio/select **Reemplazar subtítulos actuales** vs **Añadir a los existentes**.
  - Indicador de estado («Importando…») para evitar doble envío.
- **Pestaña «Medios (N)» en el Inspector:**
  - Conmutador de 3 pestañas: `Propiedades` | `Medios (N)` | `Subtítulos (N)`.
  - Botón `+ Importar archivo` arriba y lista de recursos de `project.media` con miniatura/icono, `media_id`, nombre base, tipo y duración, más botones directos de inserción en el cabezal (`+ Video`, `+ Audio`, `+ Música`, `+ Imagen` según compatibilidad).

## 6. Versionado, compilación y pruebas
- Actualizar versión a `0.11.281226` en `pyproject.toml`, `src/videdit/__init__.py`, `ui/package.json` y `ui/src/bridge.ts`.
- Crear `tests/test_phase11_manual_import.py` cubriendo:
  - `POST /api/media/import` para video, audio, música (con `loop`), imagen en `image_track`, imagen en `video_track`, solo biblioteca y reutilización de `media_id` existente.
  - `POST /api/media/upload` con subida binaria real (sin `python-multipart`), colisión de nombres (`clip.mp4` + `clip_1.mp4`) y limpieza automática ante archivo inválido.
  - `POST /api/subtitles/import` tanto por `file_path` como por `content` (modos `append=False` y `append=True`, y error 400 ante SRT malformado).
  - `POST /api/system/pick-file` con mock de `pick_local_file` (ruta devuelta y cancelación).
  - Rechazo HTTP 400 ante incompatibilidad de tipo de media con pista destino.
- Ejecutar `npm --prefix ui run build`, `node --test --experimental-strip-types ui/src/*.test.ts` y `uv run --no-sync pytest`.
- Registrar resultados en `specs/011_manual_media_import/VALIDATION.md`, `DEV_LOG.md` y `MEMORY.md`.
