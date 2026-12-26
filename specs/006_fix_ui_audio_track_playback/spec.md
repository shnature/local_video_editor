# Spec 006 — Reproducción y sincronización de `audio_track` en la vista previa de la UI

## Contexto y objetivo
Actualmente, el reproductor de vista previa de la interfaz visual (`ui/src/main.ts`, usado tanto en `videdit ui` como en el Side Pane MCP App de Antigravity) únicamente crea y sincroniza el elemento `<video>`/`<img>` correspondiente a `video_track`. Los clips de la pista secundaria `audio_track` (música de fondo o narración/monólogo independiente) se dibujan en el carril de Audio y en el inspector, pero **no suenan durante la previsualización**, a pesar de que el motor FFmpeg sí los mezcla correctamente en `render_video` y `auto_subtitles`. El objetivo de esta spec (`v0.6.<DDMMAA>`, rama `spec/006-fix-ui-audio-track-playback`) es crear, gestionar y sincronizar en tiempo real elementos `<audio>` para todos los clips de `audio_track` en la vista previa de la UI.

## Usuarios / actores
- **Usuario personal (creador):** previsualiza su video en el navegador local o en el Side Pane de Antigravity escuchando tanto el audio de `video_track` como la música de fondo y/o narraciones de `audio_track` sincronizadas con el cabezal (*playhead*).
- **Google Antigravity (agente IA):** añade o ajusta clips en `audio_track` vía MCP y el usuario puede comprobar el resultado auditivo de inmediato en la interfaz sin tener que renderizar el MP4 completo.

## Historias de usuario
- **H1:** Como usuario, quiero escuchar los clips de `audio_track` (música de fondo, narraciones o audio extraído de un video) al pulsar **Reproducir** en la UI para validar el balance de volumen y sincronización antes de exportar.
- **H2:** Como usuario, quiero que al mover el cabezal (*scrubbing*), pausar, silenciar un clip de audio, cambiar su volumen o eliminarlo (desde el inspector o desde Antigravity vía WebSocket), el sonido de la vista previa responda de forma inmediata y sin audios huérfanos sonando de fondo.

## Requisitos funcionales (criterios de aceptación en EARS)

### 1. Ciclo de vida y gestión de elementos `<audio>`
- **RF-1:** MIENTRAS exista un proyecto cargado con clips en `project.audio_track`, EL SISTEMA mantendrá un registro persistente de elementos `<audio>` (uno por `AudioClip.id`) fuera del re-render destructivo de `root.innerHTML`, cargando su fuente desde `bridge.mediaUrl(audioClip.media_id)` (aprovechando el streaming HTTP `Range` existente).
- **RF-2:** CUANDO se añada, modifique o elimine un clip de `audio_track` (desde la UI o desde Antigravity vía WebSocket/MCP) o se cierre/cambie el proyecto, EL SISTEMA reconciliará el registro de elementos `<audio>`, pausando y liberando inmediatamente cualquier elemento cuyo `id` ya no exista en `project.audio_track` o cuya fuente `media_id` haya cambiado.

### 2. Sincronización temporal con el *playhead* y controles de reproducción
- **RF-3:** MIENTRAS la vista previa esté reproduciendo (`isPlaying == true`), PARA cada clip `ac` de `audio_track` cuyo intervalo activo en el timeline `[ac.start_at, ac.start_at + (ac.source_out - ac.source_in))` contenga al `playhead` actual y que cumpla `!ac.muted` y `ac.volume > 0`, EL SISTEMA sincronizará `currentTime` a `ac.source_in + (playhead - ac.start_at)` (corrigiendo derivas `> 0.25s`) e iniciará/mantendrá su reproducción en paralelo con `<video>`.
- **RF-4:** CUANDO el `playhead` salga del intervalo activo de un clip de `audio_track`, se pulse **Pausa**, se alcance `total_duration`, o el clip esté silenciado (`muted=true`) o con `volume <= 0`, EL SISTEMA pausará inmediatamente su elemento `<audio>`.
- **RF-5:** CUANDO el usuario mueva manualmente el cabezal (*scrubbing* en la regla temporal) estando en pausa o en reproducción, EL SISTEMA reposicionará el `currentTime` de todos los clips de `audio_track` activos en el nuevo instante (y pausará los que queden fuera de rango) para que la reanudación sea inmediata y exacta.

### 3. Volumen, silencio y envolventes `fade_in` / `fade_out`
- **RF-6:** MIENTRAS un clip de `audio_track` se reproduzca en la vista previa, EL SISTEMA aplicará su volumen efectivo teniendo en cuenta `ac.volume` y las envolventes lineales `ac.fade_in` y `ac.fade_out` según la posición relativa dentro del clip, acotado al rango válido `[0.0, 1.0]` del elemento HTML `<audio>` (manteniendo en FFmpeg el soporte completo hasta `2.0` en el render final).
- **RF-7:** EL SISTEMA permitirá editar también la propiedad `Silenciado` (`muted`) directamente desde el inspector del carril de Audio en la UI (junto con `start_at`, `volume`, `fade_in` y `fade_out`), persistiendo el cambio mediante `bridge.updateAudio(...)`.

### 4. Empaquetado y consistencia en ambos modos (Navegador y MCP App)
- **RF-8:** EL SISTEMA recompilará el bundle single-file (`ui/` → `src/videdit/ui_dist/index.html`) para que la reproducción de `audio_track` funcione idénticamente tanto en `videdit ui` (navegador local) como en el Side Pane de Antigravity (`ui://videdit/editor.html`).

## Requisitos no funcionales
- **Sin fugas ni audios huérfanos:** Al re-renderizar el DOM de la UI (`render()`), los elementos `<audio>` NO deben recrearse ni duplicarse, evitando cortes o múltiples pistas superpuestas por el mismo clip.
- **Tolerancia a políticas de autoplay del navegador:** Las llamadas `audio.play()` deben manejar rechazos silenciosamente (`.catch(() => {})`) sin lanzar excepciones no controladas en consola.
- **Testabilidad:** La lógica pura de cálculo de sincronización de `audio_track` (intervalo activo, `localTime`, `shouldPlay`, `effectiveVolume` con `fade_in`/`fade_out`) debe residir en un módulo TypeScript separado y comprobable con pruebas unitarias automatizadas.
- **Versionado:** Actualizar `pyproject.toml`, `src/videdit/__init__.py` y `ui/package.json` a `0.6.<DDMMAA>`.

## Casos límite
- Múltiples clips simultáneos en `audio_track` solapados en el mismo segundo (p. ej. narración en `a1` + música de fondo en `a2`) → ambos deben reproducirse a la vez con sus respectivos volúmenes y fades.
- Clip de `audio_track` cuya fuente es un archivo de **video** con audio (`.mp4`/`.mov`) en lugar de `.mp3`/`.wav` → el elemento `<audio>` reproduce correctamente la pista de audio vía `/api/media/{media_id}`.
- Clip de `audio_track` más largo que `total_duration` del video → al llegar `playhead` a `total_duration`, se detiene la reproducción y se pausan todos los `<audio>`.
- Clip de `audio_track` con `source_in > 0` y `start_at > 0` → el tiempo local calculado debe ser exactamente `source_in + (playhead - start_at)`.
- Eliminación de un clip de `audio_track` o `undo` mientras está sonando → el `<audio>` correspondiente se pausa y se retira de inmediato.
- `volume > 1.0` (p. ej. `1.5`) → acotado a `1.0` en HTML `<audio>` sin lanzar `IndexSizeError`.

## Fuera de alcance
- Mezcla mediante Web Audio API con ganancia > 100% (`GainNode`), ecualización o visualización de formas de onda (*waveforms*).
- Reproducción de transiciones visuales `xfade` en tiempo real dentro del reproductor HTML.

## Criterios de finalización
1. Lógica pura de sincronización de `audio_track` implementada en módulo dedicado en `ui/src/` con pruebas unitarias pasando (cubriendo intervalo activo, `source_in`/`start_at`, `muted`, `fade_in`/`fade_out`, clamp de volumen `> 1.0` y múltiples clips simultáneos).
2. Integración en `ui/src/main.ts` con pool persistente de `<audio>` (sin recreación en `render()`), limpieza de audios eliminados y campo `Silenciado` en el inspector de Audio.
3. Build exitoso de `ui/` (`npm run build` → `src/videdit/ui_dist/index.html` actualizado y `< 2 MiB`) y suite completa Python en verde (`.venv\Scripts\pytest.exe -v`, 0 warnings).
4. Verificación funcional en `tests/test_server_and_ui.py` comprobando que el HTML compilado incluye el soporte de sincronización de `audio_track` y que `/api/media/{audio_media_id}` responde correctamente con `Range` (`206`).
5. Plugin local actualizado (`install-plugin`), registro en `specs/006_fix_ui_audio_track_playback/VALIDATION.md`, actualización de `MEMORY.md` y `DEV_LOG.md`, y aprobación del usuario antes de commits, push y merge a `main`.

## Dudas abiertas
*(Sin dudas bloqueantes: el alcance está acotado al bug descrito, reutiliza el streaming `/api/media/{media_id}` existente y no añade dependencias externas).*
