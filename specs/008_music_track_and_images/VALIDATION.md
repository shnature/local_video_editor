# VALIDATION — Spec 008 (Pista independiente de Música con `loop` + Imágenes superpuestas)

- **Fecha:** 2026-12-26
- **Rama:** `spec/008-music-track-and-images`
- **Versión:** `0.8.261226`

## 1. Pruebas automatizadas ejecutadas

| Suite | Comando | Resultado |
| --- | --- | --- |
| Unitarias UI (Node) | `cd ui && npm test` | **7 passed, 0 failed** (`audio_sync.test.ts` con `loop=true` + `video_sync.test.ts`) |
| Typecheck + Build UI | `cd ui && npm run build` | **OK** (`tsc --noEmit` sin errores; `src/videdit/ui_dist/index.html` = `505.37 kB`, `< 2 MiB`) |
| Suite completa Python | `.\.venv\Scripts\pytest.exe -v` | **39 passed in 18.97s, 0 warnings** (incluye 3 nuevas pruebas de Spec 008 con render FFmpeg MP4 real + `render_preview_frame` + MCP + REST + MIME `.webp`) |

## 2. Cumplimiento de criterios de aceptación (RF-1 a RF-10)
- **RF-1 / RF-2:** `AudioClip.track` (`"audio" | "music"`, defecto `"audio"`) y `AudioClip.loop` (`bool`, defecto `false`) implementados en `presets.py`, `project.py`, `editor.py`, MCP, REST y CLI con retrocompatibilidad 100%.
- **RF-3 / RF-4:** Carriles **Audio** y **Música** separados en la UI (con indicador `↻` para `loop`), soporte de `loop` en `AudioTrackPool` (`audio_sync.ts`) y en FFmpeg (`aloop=loop=-1` + recorte a `total_duration - start_at` + fades).
- **RF-5 / RF-6 / RF-7 / RF-8:** `ImageOverlay` (`project.image_track`) con CRUD completo (`add/update/remove/list_image_overlays`), composición FFmpeg con `scale`, opacidad RGBA (`colorchannelmixer`) y zonas seguras 16:9/9:16 debajo de la capa ASS, carril **Imágenes** e inspector en la UI y vista previa en vivo en `#overlay-layer`.
- **RF-9 / RF-10:** Fallback MIME explícito `image/webp` en `streaming.py`, `SKILL.md` actualizada, bundle UI recompilado, plugin local reinstalado y versión `0.8.261226`.
