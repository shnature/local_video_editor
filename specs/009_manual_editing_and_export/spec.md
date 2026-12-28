# Spec 009 — Edición manual en timeline, subtítulos y exportación

## Contexto y objetivo
Actualmente la interfaz ligera (`ui/`) permite previsualizar el proyecto y realizar ajustes básicos en el inspector, pero carece de controles cómodos para la edición manual diaria: no permite alargar ni acortar clips arrastrando sus bordes en la línea de tiempo, el inspector de audio/música no expone `source_in`/`source_out`, los subtítulos solo pueden editarse de uno en uno al seleccionarlos (sin lista completa ni selector de fuente global) y el modal de exportación únicamente lanza el render a disco sin resumen de salida, exportación de `.srt` ni descarga directa del trabajo terminado.

Esta spec incorpora herramientas de edición manual fluidas y una exportación completa tanto en el navegador local (`localhost`) como en el Side Pane de Antigravity (MCP App).

## Usuarios / actores
- **Usuario creador de contenido** que ajusta manualmente la duración de videos/música/audio, corrige textos/tiempos de subtítulos y exporta el video terminado (MP4 y opcionalmente SRT) desde la interfaz visual.
- **Agente Antigravity**, que mantiene total compatibilidad con `project.json` y sincronización en vivo con la UI.

## Historias de usuario
- **H1:** Como creador quiero alargar y acortar clips de video, audio y música arrastrando sus bordes en la línea de tiempo o editando sus tiempos de origen en el inspector, para ajustar el ritmo sin salir de la vista visual.
- **H2:** Como creador quiero mover horizontalmente bloques de audio, música, imágenes, textos y subtítulos en la línea de tiempo para sincronizarlos visualmente con el video.
- **H3:** Como creador quiero ver y editar todos los subtítulos en una lista ordenada (texto, inicio, fin, saltar al punto, añadir/eliminar) y cambiar su estilo/fuente global sin tener que cazar bloques diminutos en el timeline.
- **H4:** Como creador quiero exportar el trabajo terminado viendo un resumen del proyecto, generando el MP4 (y opcionalmente el `.srt`), y descargando los archivos resultantes directamente desde el modal de exportación.

## Requisitos funcionales (criterios de aceptación en EARS)
- **RF-1 (Arrastre de bordes en timeline — Video):** CUANDO el usuario arrastre el tirador izquierdo o derecho de un bloque de video en el timeline, EL SISTEMA mostrará la previsualización del nuevo ancho/tiempo en vivo y, al soltar, actualizará `source_in` o `source_out` respetando los límites del archivo original (`0 <= source_in < source_out <= asset.duration` para video; duración mínima `0.1s`, sin límite superior para imágenes en `video_track`).
- **RF-2 (Arrastre de bordes y desplazamiento — Audio y Música):** CUANDO el usuario arrastre el tirador izquierdo, tirador derecho o cuerpo de un bloque de audio/música en el timeline, EL SISTEMA actualizará `start_at`, `source_in` y/o `source_out` al soltar (respetando `start_at >= 0`, `0 <= source_in < source_out <= asset.duration` y deshabilitando el tirador derecho cuando `loop=true`).
- **RF-3 (Recorte numérico de Audio y Música en Inspector):** EL SISTEMA mostrará en el inspector de audio/música los campos `Inicio origen (s)` (`source_in`), `Fin origen (s)` (`source_out`) y la duración original del archivo, aplicando los cambios al pulsar «Aplicar».
- **RF-4 (Arrastre de bordes y desplazamiento — Imágenes, Textos y Subtítulos):** CUANDO el usuario arrastre el tirador izquierdo, tirador derecho o cuerpo de un bloque en los carriles de Imágenes, Textos o Subtítulos, EL SISTEMA actualizará `start` y/o `end` al soltar respetando `0 <= start < end` (duración mínima `0.1s`).
- **RF-5 (Panel completo de edición de Subtítulos):** EL SISTEMA ofrecerá una vista dedicada de Subtítulos en el inspector que muestre:
  - Configuración global: estilo (`youtube_classic` / `reels_bold`), fuente (`font`) y quemado en MP4 (`burn_in`).
  - Lista cronológica de todos los subtítulos con botón para mover el cabezal al inicio del bloque, edición directa de `start`, `end` y `text`, guardado individual y eliminación.
  - Botón para añadir un nuevo subtítulo en la posición actual del cabezal.
- **RF-6 (Modal de exportación mejorado y descarga directa):** CUANDO el usuario abra el modal de exportación, EL SISTEMA mostrará un resumen del proyecto (formato, resolución, fps, duración total, conteo de pistas y estado de subtítulos), permitirá elegir ruta `.mp4`, calidad y la opción de exportar también `.srt` junto al video.
- **RF-7 (Descarga de MP4 y SRT):** CUANDO un trabajo de render finalice con estado `completed`, EL SISTEMA habilitará el botón «Descargar MP4» servido por `GET /api/render/{job_id}/download`. MIENTRAS el proyecto tenga al menos un subtítulo, EL SISTEMA permitirá descargar el archivo `.srt` mediante `GET /api/subtitles/export.srt` y guardarlo en disco mediante `POST /api/subtitles/export`.
- **RF-8 (Manejo de errores en descarga/exportación):** SI se solicita descargar un render inexistente o no completado, ENTONCES EL SISTEMA devolverá HTTP 404/409 con mensaje claro en español. SI se intenta un recorte que viola los límites del media o los fades configurados, ENTONCES EL SISTEMA mostrará el error en toast y mantendrá el estado consistente.

## Requisitos no funcionales
- **Compatibilidad:** Funciona tanto en navegador local (`videdit ui`) como en MCP App Side Pane de Antigravity.
- **Idioma:** Todos los textos de UI, etiquetas, tooltips y mensajes de error en español.
- **Rendimiento:** Durante el arrastre en el timeline no se realizan peticiones al servidor; la mutación se envía una única vez en `pointerup`, registrando un único paso en `undo/redo`.
- **No destructividad:** Ninguna operación modifica archivos de media originales ni rompe proyectos `project.json` existentes.

## Casos límite
- Arrastrar un bloque menos de 3 px debe interpretarse como clic de selección, no como mutación.
- Arrastrar un bloque de música con `loop=true`: permite mover `start_at`, pero no alargar/acortar `source_out` con el borde derecho.
- Clip de video con `fade_in + fade_out` mayor que la nueva duración tras recortar: el backend rechaza la operación y la UI revierte visualmente al estado real del proyecto mostrando el aviso.
- Proyecto sin subtítulos: la lista de subtítulos muestra estado vacío con botón para añadir el primero; la descarga `.srt` se deshabilita.
- Exportación con ruta relativa o sin extensión `.mp4`: se conserva el comportamiento seguro del backend y el nombre de descarga usa el basename del archivo generado.

## Fuera de alcance
- Edición multipista de formas de onda (waveforms) de audio.
- Snap magnético avanzado entre clips de distintas pistas o keyframes de animación.
- Importación de archivos locales desde explorador de archivos del navegador (upload).

## Criterios de finalización
- Tests unitarios en Python (`pytest`) validando los nuevos endpoints REST (`download` MP4, `export.srt` y `POST /api/subtitles/export`) y toda la suite existente en verde.
- Tests unitarios en TypeScript/Node (`node --test`) validando la matemática de arrastre/recorte (`timeline_drag.ts`) para video, audio, música en loop, imágenes, textos y subtítulos, más los tests existentes en verde.
- Compilación limpia de la UI single-file (`npm run build`) actualizada en `src/videdit/ui_dist/index.html`.
- Versión actualizada a `0.9.281226` en `pyproject.toml`, `src/videdit/__init__.py`, `ui/package.json` y `ui/src/bridge.ts`.
- Documentación actualizada en `specs/009_manual_editing_and_export/VALIDATION.md`, `DEV_LOG.md` y `MEMORY.md`.

## Dudas abiertas
- Ninguna (alcance confirmado con el usuario).
