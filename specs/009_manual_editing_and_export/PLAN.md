# PLAN — Spec 009: Edición manual en timeline, subtítulos y exportación

## 1. Backend REST (`src/videdit/server/app.py`)
- Añadir `ExportSrtPayload(output_path: str)`.
- Añadir endpoints:
  - `GET /api/render/{job_id}/download`: valida que el job exista (`404`), que `job.status == "completed"` (`409`) y que el archivo exista en disco (`404`), devolviendo `FileResponse(path, media_type="video/mp4", filename=path.name)`.
  - `GET /api/subtitles/export.srt`: valida que haya proyecto abierto (`404`) y al menos un subtítulo (`400`), serializa con `format_srt(proj.subtitles.items)` y devuelve `Response` con `media_type="text/plain; charset=utf-8"` y `Content-Disposition: attachment; filename="<proj.name>.srt"`.
  - `POST /api/subtitles/export`: guarda el `.srt` en disco en `output_path` (usando `export_srt` de `videdit.core.editor`) y devuelve `{ "ok": true, "output_path": ..., "count": ... }`.

## 2. Lógica pura de arrastre y recorte (`ui/src/timeline_drag.ts` + `ui/src/timeline_drag.test.ts`)
- Crear `timeline_drag.ts` con tipos y funciones puras sin dependencia del DOM:
  - `DragMode = "trim-left" | "trim-right" | "move"`
  - `DragTarget`: describe el bloque inicial (`clip`, `audio`, `image`, `text`, `subtitle`), sus tiempos originales (`start`, `end`, `sourceIn`, `sourceOut`, `maxDuration`, `isImageClip`, `loop`).
  - `computeDragResult(target, mode, deltaSec)`: devuelve los nuevos valores acotados (`MIN_DURATION = 0.1`, redondeo a `0.05s`), posición/ancho visual (`visualStart`, `visualDuration`), etiqueta de feedback (`label`) y el `patch` exacto para enviar al backend.
- Crear `ui/src/timeline_drag.test.ts` cubriendo:
  - Video clip: `trim-left`, `trim-right` con límite `maxDuration`, imagen en `video_track` sin límite superior, protección de duración mínima.
  - Audio clip: `trim-left` (ajusta `start_at` y `source_in`), `trim-right` (ajusta `source_out` con límite), `move` (ajusta `start_at >= 0`).
  - Música con `loop=true`: `move` permitido, `trim-right` sin efecto.
  - Imágenes, Textos y Subtítulos: `trim-left`, `trim-right` y `move` con clamp `>= 0` y duración mínima.

## 3. Puente UI (`ui/src/bridge.ts`)
- Actualizar versión en `App` a `0.9.281226`.
- Añadir métodos:
  - `renderDownloadUrl(jobId: string): string`
  - `srtDownloadUrl(): string`
  - `exportSrtFile(outputPath: string): Promise<{ output_path: string; count: number }>` (usa `export_srt` en MCP App o `POST /api/subtitles/export` en REST).

## 4. Interfaz visual (`ui/src/main.ts` y `ui/src/styles.css`)
- **Timeline con tiradores (handles) y arrastre directo:**
  - Añadir `<div class="resize-handle left">` y `<div class="resize-handle right">` dentro de `.track-item` (omitiendo `right` en audio con `loop=true` y `move` en clips de `video_track`, que siguen siendo secuenciales).
  - Gestionar `pointerdown` / `pointermove` / `pointerup` con umbral de 3 px para diferenciar clic de selección vs arrastre; actualizar estilo CSS (`left`, `width`) y badge flotante de tiempo en vivo; en `pointerup`, invocar el método correspondiente del `bridge`.
- **Inspector de Audio / Música y Video:**
  - En Audio/Música: añadir campos `Inicio origen (s)` (`source_in`), `Fin origen (s)` (`source_out`) y nota con la duración del archivo original; enviarlos en `bridge.updateAudio`.
  - En Video: mostrar duración actual y duración máxima del archivo origen.
- **Panel completo de Subtítulos en Inspector:**
  - Añadir conmutador de vista en el inspector (`Inspector` | `Subtítulos (N)`) visible siempre en la cabecera del panel derecho.
  - En la vista `Subtítulos`:
    - Estilo global (`style_preset`), selector de **Fuente** (`font` con opción «Por defecto» + fuentes disponibles) y `burn_in`.
    - Botón `+ Añadir en cabezal`.
    - Lista cronológica editable de cada subtítulo (`▶` saltar al tiempo, `Inicio`, `Fin`, `Texto`, `Guardar`, `✕`).
- **Modal de Exportación mejorado:**
  - Resumen del trabajo terminado (formato, resolución, fps, duración, número de clips/pistas y subtítulos).
  - Checkbox «Exportar también archivo `.srt` junto al video» (habilitado si hay subtítulos).
  - Indicador visual de progreso mientras `activeJob.status === "running"`.
  - Al finalizar (`completed`): mostrar duración/resolución real, botón **⬇ Descargar MP4** y botón **⬇ Descargar .srt** (también accesible para exportar `.srt` sin renderizar).

## 5. Versionado, compilación y pruebas
- Actualizar versión a `0.9.281226` en `pyproject.toml`, `src/videdit/__init__.py`, `ui/package.json` y `ui/src/bridge.ts`.
- Añadir `tests/test_phase9_manual_editing_and_export.py` probando los nuevos endpoints REST y flujo completo de exportación/descarga MP4 + SRT.
- Ejecutar `npm run build` en `ui/`, `node --test --experimental-strip-types ui/src/*.test.ts` y `uv run --no-sync pytest`.
- Registrar resultados en `specs/009_manual_editing_and_export/VALIDATION.md`, `DEV_LOG.md` y `MEMORY.md`.
