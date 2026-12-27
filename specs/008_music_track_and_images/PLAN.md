# PLAN — Spec 008 (Pista independiente de Música con `loop` + Pista de Imágenes superpuestas)

Plan técnico detallado para implementar y validar **RF-1** a **RF-10** de `specs/008_music_track_and_images/spec.md` en la rama `spec/008-music-track-and-images` (versión `0.8.261226`).

---

## 1. Archivos a crear y modificar

### Nuevos archivos
- `tests/test_phase8_music_and_images.py` — Pruebas unitarias y de integración (modelo `AudioClip.track`/`loop`, `ImageOverlay`, retrocompatibilidad `project.json`, CRUD en `editor.py`, MCP, REST, render MP4 real con FFmpeg + `render_preview_frame` con PNG transparente + música en bucle).

### Archivos modificados
- `src/videdit/models/presets.py` — Añadir enums `AudioTrackKind` (`"audio"`, `"music"`) e `ImagePosition` (`top_safe`, `center`, `bottom_safe`, `top_left`, `top_right`, `bottom_left`, `bottom_right`, `custom`).
- `src/videdit/models/project.py` — Añadir `track: AudioTrackKind = AudioTrackKind.AUDIO` y `loop: bool = False` en `AudioClip`; añadir modelo `ImageOverlay` y campo `image_track: list[ImageOverlay] = Field(default_factory=list)` en `Project`.
- `src/videdit/core/editor.py` — Actualizar `add_audio_clip` / `update_audio_clip` para aceptar `track` y `loop`; añadir CRUD `add_image_overlay`, `update_image_overlay`, `remove_image_overlay`, `list_image_overlays`; incluir `image_overlay_count` y `music_clip_count` en `get_project_summary`.
- `src/videdit/media/compiler.py` — Componer `project.image_track` en `build_video_graph` (después de `video_track`/`xfade` y antes de la capa ASS, con `scale`, opacidad `rgba`/`colorchannelmixer`, zonas seguras 16:9/9:16 y `overlay=...:enable='between(t,start,end)'`); soportar `aclip.loop` en `build_render_command` mediante `aloop=loop=-1:size=2e+09` + recorte a `total_duration - start_at` + fades.
- `src/videdit/server/streaming.py` — Registrar fallback explícito de MIME para `.webp` (`image/webp`), `.png`, `.jpg`, `.jpeg`, `.mp4`, `.m4a`, `.mp3`, `.wav` en Windows.
- `src/videdit/server/app.py` — Actualizar `AddAudioPayload` / `UpdateAudioPayload` (`track`, `loop`); añadir endpoints REST `POST /api/images`, `PATCH /api/images/{image_id}`, `DELETE /api/images/{image_id}`.
- `src/videdit/mcp_server/server.py` — Actualizar `add_audio_clip` / `update_audio_clip` (`track`, `loop`); añadir herramientas MCP `add_image_overlay`, `update_image_overlay`, `remove_image_overlay`, `list_image_overlays`.
- `src/videdit/cli.py` — Añadir `--track` y `--loop` en `videdit audio add/update`; añadir subgrupo `videdit image` (`add`, `update`, `remove`, `list`).
- `ui/src/types.ts` — Añadir `AudioTrackKind`, `ImagePosition`, `ImageOverlay`, `track`/`loop` en `AudioClip`, `image_track` en `Project`, y selección `{ kind: "image"; id: string }`.
- `ui/src/audio_sync.ts` y `ui/src/audio_sync.test.ts` — Soportar `clip.loop` en `computeAudioClipState` (extensión hasta `totalDuration`, `localTime = source_in + (elapsed % duration)`, fades sobre la duración efectiva) y añadir pruebas unitarias de `loop`.
- `ui/src/bridge.ts` — Añadir `updateImage` / `removeImage` (REST y MCP App) y actualizar versión a `0.8.261226`.
- `ui/src/styles.css` y `ui/src/main.ts` — Añadir carriles **Música** e **Imágenes** en el timeline (6 carriles: Video, Audio, Música, Imágenes, Textos, Subtítulos), renderizar `image_track` en `#overlay-layer` (debajo de textos y subtítulos, respetando posición, escala y opacidad), añadir inspector de `image` y campos `Carril` + `Repetir en bucle (loop)` en el inspector de Audio/Música.
- `src/videdit/ui_dist/index.html` — Recompilar con `npm run build`.
- `antigravity-plugin/skills/video-editor/SKILL.md` — Documentar `track="music"`, `loop=True` y las herramientas de `image_track`.
- `pyproject.toml`, `src/videdit/__init__.py`, `ui/package.json` — Actualizar versión a `0.8.261226`.

---

## 2. Detalle técnico clave

### 2.1 Composición de `image_track` en FFmpeg (`compiler.py`)
- En `build_video_graph`, tras construir `video_label` (`[vbase]` / `[v0]`) y antes de aplicar `ass_path`:
  - Para cada `ov` en `project.image_track`:
    - Validar `asset.type == MediaType.IMAGE` y existencia del archivo.
    - Añadir entrada `["-i", str(resolved_img)]` con índice `img_idx`.
    - `target_w = max(2, int(round(width * ov.scale)))`.
    - Filtro de imagen: `[{img_idx}:v]scale={target_w}:-2:force_original_aspect_ratio=decrease,format=rgba` (+ `,colorchannelmixer=aa={ov.opacity:.4f}` si `ov.opacity < 1.0`) `[img{i}]`.
    - Coordenadas `(x_expr, y_expr)` en zonas seguras:
      - En Reels 9:16: margen izq `7.5%`, der `14.8%`, sup `14%`, inf `24%`.
      - En YouTube 16:9: margen `5%` en todos los bordes.
      - En `custom`: `x = round(ov.x * W) - w/2`, `y = round(ov.y * H) - h/2`.
    - Overlay temporal: `{cur_v}[img{i}]overlay=x={x_expr}:y={y_expr}:enable='between(t,{ov.start:.6f},{ov.end:.6f})'{next_v}`.
- Devolver `next_input_idx` (o calcular `len(project.video_track) + len(project.image_track)`) para que `audio_track` continúe con el índice de entrada exacto.

### 2.2 Audio en bucle `loop=True` (`compiler.py` y `audio_sync.ts`)
- En `compiler.py`:
  - Si `aclip.loop` es `False`: comportamiento actual sin cambios.
  - Si `aclip.loop` es `True`:
    - `eff_dur = max(0.01, total_duration - aclip.start_at)`.
    - Cadena: `[{idx}:a]atrim=duration={dur:.6f},asetpts=PTS-STARTPTS,aformat=sample_rates=48000:channel_layouts=stereo,aloop=loop=-1:size=2000000000,atrim=duration={eff_dur:.6f},asetpts=PTS-STARTPTS,volume={aclip.volume:.4f}` + `fade_in` + `fade_out` (en `eff_dur - fade_out`) + `adelay`.
- En `ui/src/audio_sync.ts`:
  - `computeAudioClipState(clip, playhead, isPlaying, totalDuration)`:
    - Si `clip.loop`: `clipEnd = totalDuration ?? Infinity`, `localTime = clip.source_in + (elapsed % duration)`.

---

## 3. Pasos de implementación y validación
1. **Paso 1:** Versionado (`0.8.261226`), modelos (`presets.py`, `project.py`) y `editor.py`.
2. **Paso 2:** Compilador FFmpeg (`compiler.py`) y MIME `.webp` (`streaming.py`).
3. **Paso 3:** Servidor REST (`app.py`), MCP (`server.py`), CLI (`cli.py`) y `SKILL.md`.
4. **Paso 4:** UI (`types.ts`, `audio_sync.ts`, `audio_sync.test.ts`, `bridge.ts`, `styles.css`, `main.ts`) + `npm test` + `npm run build`.
5. **Paso 5:** Suite `tests/test_phase8_music_and_images.py` + `pytest -v` (render MP4 real + `render_preview_frame` con PNG transparente verificado visualmente).
6. **Paso 6:** `install-plugin`, `VALIDATION.md`, `MEMORY.md`, `DEV_LOG.md`, y solicitar aprobación para commit + push y merge a `main` (`v0.8.261226`).
