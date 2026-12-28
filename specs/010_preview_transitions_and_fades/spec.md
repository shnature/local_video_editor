# Spec 010 — Previsualización de transiciones y fade in/out en el editor

## Contexto y objetivo
Actualmente, cuando el usuario añade una transición entre clips (`crossfade`, `fade_black`, `slide_left`, `slide_right`, `wipe_left`, `wipe_right`) o configura `fade_in` / `fade_out` en un clip de `video_track`, esos efectos solo se ven y se oyen al exportar el MP4 final con FFmpeg. En el reproductor de vista previa de la UI (`ui/`), el escenario solo renderiza un único clip a la vez sin aplicar opacidad/transformaciones de transición ni atenuación de volumen por fade, lo que impide comprobar visualmente el ritmo y las transiciones antes de exportar.

Esta spec implementa la previsualización fiel en tiempo real de las 6 transiciones soportadas y de los `fade_in`/`fade_out` (visuales y de audio) tanto en reproducción continua como en pausa (*scrubbing*).

## Usuarios / actores
- **Usuario editor** que ajusta transiciones y fundidos de entrada/salida y quiere verlos y escucharlos en la vista previa del navegador o del Side Pane de Antigravity antes de renderizar.

## Historias de usuario
- **H1:** Como creador quiero ver en la vista previa del editor las 6 transiciones configuradas entre clips (`crossfade`, `fade_black`, `slide_left`, `slide_right`, `wipe_left`, `wipe_right`) para validar su duración y estilo sin tener que exportar el video.
- **H2:** Como creador quiero ver el fundido visual (desde/hacia negro) y escuchar el fundido de audio (`fade_in` y `fade_out`) de cada clip de `video_track` directamente en el reproductor del editor.
- **H3:** Como creador quiero que al clicar o mover el cabezal manualmente sobre una zona de transición o fade (en pausa), el fotograma mostrado refleje el progreso exacto de la transición o fundido.

## Requisitos funcionales (criterios de aceptación en EARS)
- **RF-1 (Cálculo de solapamiento de transición):** CUANDO el cabezal (`playhead`) se encuentre dentro del intervalo de solapamiento entre un clip saliente (`clip[i]` con `transition_out`) y el clip entrante (`clip[i+1]`), EL SISTEMA calculará el progreso normalizado `p ∈ [0, 1]` de la transición y sincronizará simultáneamente ambos clips (video o imagen) en dos capas del reproductor.
- **RF-2 (Previsualización visual de las 6 transiciones):** MIENTRAS `playhead` esté en una transición con progreso `p ∈ [0, 1]`, EL SISTEMA aplicará en tiempo real los estilos visuales equivalentes a FFmpeg:
  - `crossfade`: el clip saliente desvanece (`opacity: 1 - p`) mientras el entrante aparece (`opacity: p`).
  - `fade_black`: el clip saliente funde a negro en la primera mitad (`p ∈ [0, 0.5]`) y el entrante aparece desde negro en la segunda mitad (`p ∈ [0.5, 1]`).
  - `slide_left`: el clip entrante entra deslizándose desde la derecha hacia la izquierda (`translateX((1 - p) * 100%)`) desplazando al saliente (`translateX(-p * 100%)`).
  - `slide_right`: el clip entrante entra deslizándose desde la izquierda hacia la derecha (`translateX(-(1 - p) * 100%)`) desplazando al saliente (`translateX(p * 100%)`).
  - `wipe_left`: el clip entrante se revela progresivamente de derecha a izquierda mediante `clip-path: inset(0 0 0 ${(1 - p) * 100}%)` sobre el saliente.
  - `wipe_right`: el clip entrante se revela progresivamente de izquierda a derecha mediante `clip-path: inset(0 ${(1 - p) * 100}% 0 0)` sobre el saliente.
- **RF-3 (Fade in / fade out visual en `video_track`):** CUANDO un clip de video o imagen en `video_track` tenga `fade_in > 0` o `fade_out > 0`, EL SISTEMA aplicará un fundido desde/hacia negro (opacidad progresiva de `0` a `1` durante los primeros `fade_in` segundos y de `1` a `0` durante los últimos `fade_out` segundos) sobre la capa del clip (y su fondo desenfocado `blur_bg` si aplica).
- **RF-4 (Fade in / fade out y crossfade de audio en `video_track`):** CUANDO se reproduzca un clip de video con `fade_in`/`fade_out` o durante una transición entre dos clips de video, EL SISTEMA modulará el volumen efectivo de cada `<video>` combinando `clip.volume`, los factores de fade (`fade_in`/`fade_out`) y el crossfade de audio (`1 - p` para el saliente, `p` para el entrante), respetando `muted` y acotando a `[0.0, 1.0]`.
- **RF-5 (Soporte en reproducción y en pausa/scrubbing):** EL SISTEMA aplicará exactamente el mismo cálculo determinista tanto durante la reproducción continua (`Play`) como al mover el cabezal manualmente en pausa (*scrubbing*), de modo que el estado visual coincida con la posición del cabezal.
- **RF-6 (Transiciones mixtas video ↔ imagen y modos de encuadre):** EL SISTEMA soportará transiciones entre dos videos, entre video e imagen, o entre dos imágenes, respetando el `fit_mode` (`cover`, `fit`, `blur_bg`) de cada clip de forma independiente.
- **RF-7 (Limpieza fuera de transición):** CUANDO `playhead` salga de la zona de transición, EL SISTEMA ocultará y pausará la capa secundaria sin dejar estilos residuales (`transform`, `clip-path`, `opacity`) ni fugas de audio.

## Requisitos no funcionales
- **Rendimiento:** Sin re-renderizar el DOM completo en cada fotograma (`requestAnimationFrame`); las actualizaciones se aplican directamente sobre los nodos del escenario (`stage`).
- **Testabilidad:** La matemática de transiciones, progreso `p`, estilos CSS y factores de volumen debe vivir en un módulo TypeScript puro con pruebas unitarias en Node (`node --test`).
- **Compatibilidad:** Funciona tanto en navegador local (`videdit ui`) como en el Side Pane de Antigravity (MCP App), sin modificar `project.json` ni el compilador FFmpeg.

## Casos límite
- Clip único en `video_track` con `fade_in` y `fade_out` (sin transiciones).
- Dos clips consecutivos que referencian el **mismo `media_id`** (por ejemplo tras un `split_clip` con transición entre ambas mitades): las dos capas del escenario deben poder reproducir independientemente distintos `localTime` del mismo archivo.
- `playhead` exactamente en el límite `timeline_start` o `timeline_end` de una transición (`p = 0` o `p = 1`).
- Clip con `fade_in = 0` y `fade_out = 0` sin transición: opacidad `1`, sin transformaciones ni recorte `clip-path`.
- Clip con `muted = true` durante una transición: mantiene silencio (`muted = true`, `volume = 0`).

## Fuera de alcance
- Cambios en el motor de renderizado FFmpeg (`compiler.py` / `renderer.py`), que ya renderiza correctamente transiciones y fades.
- Nuevos tipos de transición fuera de los 6 ya definidos en `TransitionType`.
- Fades sobre textos, imágenes superpuestas (`image_track`) o subtítulos.

## Criterios de finalización
- Tests unitarios en Node (`node --test`) cubriendo los 6 tipos de transición, `fade_in`/`fade_out` visual y de audio, casos límite (`p = 0`, `p = 0.5`, `p = 1`, mismo `media_id`, `muted`) y tests existentes en verde.
- Build limpio de la UI (`npm --prefix ui run build`) generando `src/videdit/ui_dist/index.html` sin errores de TypeScript.
- Suite completa de Python (`uv run --no-sync pytest`) en verde.
- Versión actualizada a `0.10.281226` en `pyproject.toml`, `src/videdit/__init__.py`, `ui/package.json` y `ui/src/bridge.ts`.
- Documentación de validación en `specs/010_preview_transitions_and_fades/VALIDATION.md`, `DEV_LOG.md` y `MEMORY.md`.

## Dudas abiertas
- Ninguna (alcance confirmado con el usuario).
