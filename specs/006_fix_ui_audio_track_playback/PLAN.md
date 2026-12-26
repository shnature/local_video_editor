# PLAN — Spec 006 (Reproducción y sincronización de `audio_track` en la vista previa de la UI)

Plan técnico detallado para implementar y validar **RF-1** a **RF-8** de `specs/006_fix_ui_audio_track_playback/spec.md` en la rama `spec/006-fix-ui-audio-track-playback` (versión `0.6.261226`).

---

## 1. Archivos a crear y modificar

### Nuevos archivos
- `ui/src/audio_sync.ts` — Lógica pura de sincronización de `audio_track` y gestor persistente de elementos `<audio>` (`computeAudioClipState` y `AudioTrackPool`).
- `ui/src/audio_sync.test.ts` — Pruebas unitarias ejecutables directamente con el test runner nativo de Node (`node --test`, cero dependencias extra).

### Archivos modificados
- `ui/package.json` — Actualizar versión a `0.6.261226` y añadir script `"test": "node --test src/audio_sync.test.ts"`.
- `ui/src/bridge.ts` — Actualizar versión reportada de MCP App a `0.6.261226`.
- `ui/src/main.ts` — Integrar `AudioTrackPool` persistente fuera de `render()` en `syncStageMedia()`, `togglePlay()`, fin de reproducción y estado sin proyecto; añadir campo `Silenciado` (`muted`) en el inspector de Audio.
- `src/videdit/ui_dist/index.html` — Recompilar mediante `npm run build` en `ui/`.
- `pyproject.toml`, `src/videdit/__init__.py` — Actualizar versión a `0.6.261226`.
- `tests/test_server_and_ui.py` — Añadir cobertura de `audio_track` (streaming HTTP `Range` `206` sobre archivo de audio en `audio_track`, mutación `PATCH /api/audio/{id}` con `muted`, y verificación del bundle compilado).

---

## 2. Detalle técnico por componente

### 2.1 Sincronización pura (`ui/src/audio_sync.ts`)
- `computeAudioClipState(clip: AudioClip, playhead: number, isPlaying: boolean)`:
  - Calcula `duration = Math.max(0, clip.source_out - clip.source_in)` y `clipEnd = clip.start_at + duration`.
  - Determina `active = duration > 0 && playhead >= clip.start_at && playhead < clipEnd`.
  - Calcula `elapsed = Math.max(0, playhead - clip.start_at)` y `remaining = Math.max(0, clipEnd - playhead)`.
  - Calcula `localTime = Math.min(clip.source_out, clip.source_in + elapsed)`.
  - Calcula envolvente lineal de `fade_in` / `fade_out`:
    - Si `clip.fade_in > 0 && elapsed < clip.fade_in`: factor `elapsed / clip.fade_in`.
    - Si `clip.fade_out > 0 && remaining < clip.fade_out`: factor `remaining / clip.fade_out`.
  - Calcula `volume = Math.min(1, Math.max(0, clip.volume * fadeFactor))` (evitando `IndexSizeError` si `clip.volume > 1.0`).
  - `shouldPlay = isPlaying && active && !clip.muted && volume > 0`.
- `AudioTrackPool`:
  - Recibe una factoría opcional de elementos de audio (`createElement = () => new Audio()`) para permitir pruebas unitarias sin navegador.
  - `reconcile(clips, getMediaUrl)`:
    - Para cada `id` en el `Map` que ya no esté en `clips`: pausa, limpia `src` y elimina del `Map`.
    - Para cada `clip` en `clips`: crea elemento si no existe y actualiza `src` solo si cambió `media_id` o `url`.
  - `sync(clips, playhead, isPlaying, getMediaUrl)`:
    - Ejecuta `reconcile`.
    - Para cada `clip`: aplica `volume`, `muted`, ajusta `currentTime` si está en pausa dentro del intervalo activo o si la deriva supera `0.25s`, y llama a `play()` (capturando promesas rechazadas) cuando `shouldPlay` o `pause()` en caso contrario.
  - `pauseAll()` y `clear()`.

### 2.2 Integración en `ui/src/main.ts`
- `const audioPool = new AudioTrackPool();` a nivel de módulo (nunca se destruye al ejecutar `root.innerHTML = ...`).
- Cuando `state` cambia y `!state.has_project || !state.project`, llamar a `audioPool.clear()`.
- Dentro de `syncStageMedia()`, sincronizar `audioPool.sync(state.project.audio_track, playhead, isPlaying, (id) => bridge.mediaUrl(id))` (incluso si `video_track` estuviera vacío o en un tramo con `audio_track`).
- Al pausar o llegar al final del timeline, `audioPool.pauseAll()`.
- En el inspector de `audio`, añadir `<select id="inp-a-muted">` y enviarlo en `bridge.updateAudio(audioId, { ..., muted })`.

---

## 3. Pasos de implementación y validación

1. **Paso 1:** Actualizar versión a `0.6.261226` (`pyproject.toml`, `src/videdit/__init__.py`, `ui/package.json`, `ui/src/bridge.ts`).
2. **Paso 2:** Implementar `ui/src/audio_sync.ts` y `ui/src/audio_sync.test.ts`, y ejecutar `npm test` en `ui/`.
3. **Paso 3:** Integrar `AudioTrackPool` y control `Silenciado` en `ui/src/main.ts`, y recompilar `src/videdit/ui_dist/index.html` (`npm run build` en `ui/`).
4. **Paso 4:** Ampliar `tests/test_server_and_ui.py` y ejecutar `.venv\Scripts\pytest.exe -v` (0 warnings) + `.venv\Scripts\python.exe -m videdit.cli install-plugin`.
5. **Paso 5:** Redactar `specs/006_fix_ui_audio_track_playback/VALIDATION.md`, actualizar `MEMORY.md` y `DEV_LOG.md`, y solicitar aprobación para commit + push en la rama y merge a `main` (`v0.6.261226`).
