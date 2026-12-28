# VALIDATION — Spec 011: Importación manual de medios y subtítulos (`v0.11.281226`)

## Fecha
2026-12-28

## Criterios de finalización verificados
- [x] **RF-1 / RF-7 (Entradas UI + Pestaña Medios):** Botón `+ Importar` en la barra superior, botones `+` por carril (**Video**, **Audio**, **Música**, **Imág.**, **Subs**) y pestaña **Medios (N)** en el inspector para reutilizar recursos de `project.media` en la posición del cabezal.
- [x] **RF-2 (Selector nativo + ruta local + subida sin dependencias):** Implementado `src/videdit/server/file_picker.py` (`POST /api/system/pick-file`), importación por ruta sin copiar (`POST /api/media/import`) y subida binaria en streaming sin `python-multipart` (`POST /api/media/upload`) hacia `imported_media/` con nombres únicos y limpieza ante error.
- [x] **RF-3 / RF-4 / RF-5 (Video, Audio, Música e Imágenes):** Validación de compatibilidad de tipos, opciones contextuales (volumen, `loop`, duración, inicio) y elección de destino para imágenes (`image_track`, `video_track` o solo biblioteca). Ampliado soporte de audio a `.aac`, `.ogg` y `.flac`.
- [x] **RF-6 (Subtítulos `.srt`):** Importación por ruta local o contenido subido (`POST /api/subtitles/import` + `import_srt_content`) con modo **Reemplazar** o **Añadir** (`append`).
- [x] **RF-8 / RF-9 (Errores, atomicidad e historial):** Operaciones envueltas en `session.mutate(...)` con soporte `undo/redo`, guardado atómico y notificación WebSocket `/ws`.
- [x] **Versionado:** Actualizado a `0.11.281226` en `pyproject.toml`, `src/videdit/__init__.py`, `ui/package.json` y `ui/src/bridge.ts`.

## Resultados de pruebas
- **Build UI (`npm --prefix ui run build`):** `tsc --noEmit && vite build` → `src/videdit/ui_dist/index.html` (`540.35 kB`, 0 errores TS).
- **Tests Node (`node --test --experimental-strip-types ui/src/*.test.ts`):** **19 passed, 0 failed** (incluyendo 4 nuevos en `media_import.test.ts`).
- **Tests Python (`uv run --no-sync pytest`):** **46 passed, 0 failed** en `18.19s` (incluyendo 4 nuevos en `tests/test_phase11_manual_import.py`).
