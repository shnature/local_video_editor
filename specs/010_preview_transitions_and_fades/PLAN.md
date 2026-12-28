# PLAN — Spec 010: Previsualización de transiciones y fade in/out en el editor

## 1. Módulo puro de composición de escenario (`ui/src/stage_compose.ts` + `ui/src/stage_compose.test.ts`)
Crear un módulo TypeScript puro, sin dependencias del DOM, responsable de calcular el estado exacto de las dos capas del reproductor (`slot 0` y `slot 1`) para cualquier `playhead`:

- **Funciones puras:**
  - `computeClipFadeFactor(clipElapsed: number, duration: number, fadeIn: number, fadeOut: number): number`
    - Calcula el factor `[0, 1]` de fundido de entrada (`clipElapsed < fadeIn`) y salida (`clipElapsed > duration - fadeOut`). Si `fadeIn` y `fadeOut` se aplican sobre el mismo clip, multiplica/acota ambos factores en `[0, 1]`.
  - `computeStageComposition(clips: ClipSummary[], playhead: number): StageComposition`
    - Determina si `playhead` cae en un único clip activo o dentro de la ventana de solapamiento de una transición entre `clips[i]` (saliente) y `clips[i+1]` (entrante), donde el solapamiento es `[clips[i+1].timeline_start, clips[i].timeline_end]` con progreso normalizado `p = clamp((playhead - overlapStart) / transDuration, 0, 1)`.
    - **Asignación estable por paridad (`clip.index % 2`):** asigna cada clip a la capa `0` (índice par) o `1` (índice impar). Así dos clips consecutivos en transición siempre ocupan capas distintas (incluso si comparten el mismo `media_id` tras un `split_clip`) y al terminar la transición el clip entrante continúa en el mismo `<video>` sin recargar ni parpadear.
    - Calcula por cada capa activa (`StageLayerState`):
      - `slot`: `0 | 1`
      - `clip`: `ClipSummary`
      - `localTime`: `Math.max(0, clip.source_in + (playhead - clip.timeline_start))`
      - `opacity`: combinación del factor `fade_in`/`fade_out` del clip y la curva visual de la transición:
        - `crossfade`: saliente `aFade` (debajo, `zIndex: 1`), entrante `p * bFade` (encima, `zIndex: 2`) — compuesto exacto `p·B + (1-p)·A`.
        - `fade_black`: en `p <= 0.5`, saliente `(1 - 2p) * aFade` y entrante `0`; en `p > 0.5`, saliente `0` y entrante `(2p - 1) * bFade`.
        - `slide_left` / `slide_right` / `wipe_left` / `wipe_right`: saliente `aFade` (`zIndex: 1`), entrante `bFade` (`zIndex: 2`).
      - `transform`:
        - `slide_left`: saliente `translateX(${-p * 100}%)`, entrante `translateX(${(1 - p) * 100}%)`.
        - `slide_right`: saliente `translateX(${p * 100}%)`, entrante `translateX(${-(1 - p) * 100}%)`.
        - resto: `""`.
      - `clipPath`:
        - `wipe_left`: entrante `inset(0 0 0 ${(1 - p) * 100}%)`.
        - `wipe_right`: entrante `inset(0 ${(1 - p) * 100}% 0 0)`.
        - resto: `""`.
      - `zIndex`: `1` (saliente o único) o `2` (entrante en transición).
      - `effectiveVolume`: `clip.muted ? 0 : clamp(clip.volume * clipFadeFactor * transAudioGain, 0, 1)`, con `transAudioGain = 1 - p` (saliente) y `p` (entrante) durante la transición.
      - `muted`: `clip.muted || effectiveVolume <= 0.0001`.

- **Pruebas unitarias (`ui/src/stage_compose.test.ts`):**
  - Clip único sin fades (`opacity = 1`, `transform = ""`, `clipPath = ""`, `effectiveVolume = clip.volume`).
  - `fade_in` y `fade_out` (inicio, mitad del fade, zona plana, salida, `muted = true`).
  - Las 6 transiciones (`crossfade`, `fade_black`, `slide_left`, `slide_right`, `wipe_left`, `wipe_right`) en `p = 0`, `p = 0.25`, `p = 0.5`, `p = 0.75`, `p = 1`.
  - Asignación por paridad de `slot` (clips consecutivos con mismo `media_id` en capas distintas, continuidad sin salto al salir de la transición).
  - Limpieza de la capa inactiva cuando no hay transición.

## 2. Estructura de doble capa en el reproductor (`ui/src/main.ts` y `ui/src/styles.css`)
- **Estilos (`ui/src/styles.css`):**
  - Añadir `.stage-layer` (`position: absolute; inset: 0; width: 100%; height: 100%; overflow: hidden; background: #000; pointer-events: none; will-change: opacity, transform, clip-path;`).
  - Ajustar `z-index` para que `.stage-layer` quede debajo de `#media-error-banner`, `#overlay-layer` (imágenes superpuestas, textos, subtítulos) y `.safe-zones`.
- **DOM del escenario (`ui/src/main.ts`):**
  - Reemplazar la capa única por dos capas gemelas:
    - `#stage-layer-0` (con `#stage-blur-video-0`, `#stage-blur-image-0`, `#stage-video-0`, `#stage-image-0`)
    - `#stage-layer-1` (con `#stage-blur-video-1`, `#stage-blur-image-1`, `#stage-video-1`, `#stage-image-1`)
  - En `syncStageMedia()`:
    - Llamar a `computeStageComposition(state.summary.clips, playhead)`.
    - Para cada capa `0` y `1`:
      - Si está activa en la composición: sincronizar su `<video>`/`<img>` (y su `blur_bg`), aplicar `effectiveVolume`/`muted`, y actualizar `display: "block"`, `opacity`, `transform`, `clipPath` y `zIndex` directamente sobre `.stage-layer`.
      - Si está inactiva: ocultar la capa (`display: "none"`), resetear estilos residuales (`opacity`, `transform`, `clipPath`) y pausar sus elementos `<video>` para evitar fugas de audio.
  - En `bindEvents()`: registrar listeners `loadedmetadata`, `loadeddata`, `error` y `load` para ambos pares de elementos (`0` y `1`) para que `applyPendingVideoSeek` y el banner de error funcionen en las dos capas.
  - En pausa (*scrubbing* al clicar la regla o saltar desde subtítulos) y al pausar reproducción (`togglePlay`), `updatePlayheadVisuals()` → `syncStageMedia()` aplicará automáticamente el estado exacto de la transición/fade en ese instante.

## 3. Versionado, compilación y verificación
- Actualizar versión a `0.10.281226` en `pyproject.toml`, `src/videdit/__init__.py`, `ui/package.json` y `ui/src/bridge.ts`.
- Ejecutar:
  - `npm --prefix ui run build` → compilar `src/videdit/ui_dist/index.html` sin errores TS.
  - `node --test --experimental-strip-types ui/src/audio_sync.test.ts ui/src/timeline_drag.test.ts ui/src/stage_compose.test.ts` → verificar tests JS/TS en verde.
  - `uv run --no-sync pytest` → verificar que toda la suite Python siga en verde.
- Documentar resultados en `specs/010_preview_transitions_and_fades/VALIDATION.md`, `DEV_LOG.md` y `MEMORY.md`.
