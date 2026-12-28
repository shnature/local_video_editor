---
name: video-editor
description: >-
  Opera el editor de video local videdit (vía MCP) para montar videos sencillos de
  YouTube (16:9) e Instagram Reels (9:16): importar media, cortar/dividir/reordenar
  clips, transiciones, música de fondo, textos, subtítulos (.srt/.ass), verificación
  visual por fotogramas y renderizado MP4. Usar siempre que el usuario pida editar,
  recortar, subtitular o montar videos locales con videdit.
---

# Guía de Edición de Video Local (`videdit`)

Esta skill enseña el flujo recomendado para operar las herramientas MCP del servidor `videdit` de forma fiable, no destructiva y con verificación visual.

## Reglas esenciales
1. **Edición estrictamente no destructiva:** nunca modifiques, renombres ni borres los archivos originales del usuario. Todas las ediciones viven en `project.json`.
2. **Usa `undo` / `redo` cuando el usuario pida revertir:** cada herramienta mutadora guarda un snapshot en sesión.
3. **Verificación visual obligatoria antes de renderizar:** si añadiste textos, subtítulos o mezclaste relaciones de aspecto (16:9 ↔ 9:16), extrae al menos 1–2 fotogramas con `render_preview_frame` y revísalos con `read_file` para confirmar que no hay recortes ni solapamientos antes de lanzar `render_video`.

## Presets y buenas prácticas

| Plataforma | Preset | Resolución | Encuadre típico | Subtítulos |
| :--- | :--- | :--- | :--- | :--- |
| **YouTube Horizontal** | `youtube_1080p` | `1920x1080` (16:9) | `cover` o `blur_bg` (para clips verticales) | `youtube_classic` (~35–42 car./línea, máx. 2 líneas) |
| **Instagram Reels / Shorts** | `instagram_reels` | `1080x1920` (9:16) | `cover` o `blur_bg` (para clips horizontales) | `reels_bold` (~18–24 car./línea, máx. 2 líneas) |

### Zonas seguras en Reels (9:16)
- Usa siempre los presets de posición `top_safe`, `center`, `lower_third` o `bottom_safe` (ya respetan automáticamente ≥ 12% superior, ≥ 22% inferior y ≥ 14% margen derecho para no tapar los botones de Instagram).
- Evita coordenadas `custom` cerca del borde inferior (`y > 0.78`) o derecho (`x > 0.85`).

### Fuentes
- La fuente por defecto es `Segoe UI`. Llama a `list_fonts` si el usuario quiere otra fuente disponible en Windows o en una carpeta `fonts/` local.

## Flujo de trabajo recomendado
1. **Crear o abrir proyecto:** `create_project(project_path, preset=...)` o `open_project(project_path)`.
2. **Inspeccionar e importar media:** `import_media(file_path)` (devuelve `media_id`, duración, resolución y si tiene audio).
3. **Montar secuencia:** `add_clip`, `trim_clip`, `split_clip`, `move_clip`, `update_clip` (`fit_mode`, `volume`, `muted`, `fade_in`, `fade_out`).
4. **Transiciones, audio/música e imágenes superpuestas:**
   - `set_transition(clip_id, transition_type="crossfade", duration=0.4)` — recuerda que las transiciones solapan clips y acortan `total_duration`; revisa `summary.total_duration` antes de sincronizar textos/subtítulos.
   - `add_audio_clip(media_id, track="audio", ...)` para narración/efectos y `add_audio_clip(media_id, track="music", loop=True, volume=0.15, fade_in=0.5, fade_out=1.0)` para música de fondo en carril separado (con bucle automático hasta el final del video).
   - `add_image_overlay(media_id, start, end, position="center", scale=0.35, opacity=1.0)` para superponer imágenes PNG/JPG/WebP encima del video (siempre debajo de textos y subtítulos), además de `add_clip` para imágenes secuenciales a pantalla completa.
5. **Textos y subtítulos:**
   - `add_text(...)` para títulos/rótulos.
   - `import_srt(...)`, `set_subtitles(...)` o **`auto_subtitles(...)`** (transcripción 100% local con `faster-whisper`) + `set_subtitle_style(style_preset=..., burn_in=True)`.
   - Usa `remove_clip_silences(clip_id)` para eliminar pausas largas de clips hablados, `set_subtitle_style(..., position="center"|"top_safe"|"lower_third"|"bottom_safe"|"custom", x=..., y=...)` para ubicar subtítulos, y `save_style_template` / `apply_style_template` para reutilizar estilos propios.
6. **Autoverificación visual:** llama a `render_preview_frame(at_seconds=..., output_path=...)` en instantes clave (donde haya título + subtítulo o transición) e inspecciona la imagen con `read_file`.
7. **Revisión interactiva (opcional):** llama a `open_editor_ui()` para abrir la interfaz visual ligera (reproductor con overlays, zonas seguras y línea de tiempo de 6 carriles: Video, Audio, Música, Imágenes, Textos y Subtítulos) directamente en el Side Pane de Antigravity.
8. **Render final:** llama a `render_video(output_path=..., quality="standard")` (o `background=True` + `get_render_status(job_id)` en videos largos).
