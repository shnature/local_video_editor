# PLAN — Spec 002 (Fase 2: Transiciones, Audio Auxiliar, Textos, Subtítulos y Previews)

Plan técnico detallado para implementar y validar **RF-1** a **RF-20** de `specs/002_fase2_transiciones_textos_subtitulos/spec.md` en la rama `spec/002-fase2-transiciones-textos-subtitulos` (versión `0.2.261226`).

---

## 1. Archivos a crear y modificar

### Nuevos archivos
- `src/videdit/core/srt.py` — Parser y serializador `.srt` (UTF-8 con/sin BOM, CRLF/LF, validación de timestamps y orden cronológico).
- `src/videdit/media/fonts.py` — Descubrimiento de fuentes recomendadas disponibles en Windows + detección automática de carpeta `fonts/` (del proyecto o del repositorio) para pasar `fontsdir` a `libass`.
- `src/videdit/media/ass_generator.py` — Generador `.ass` (UTF-8, `PlayResX`/`PlayResY`, estilos `youtube_classic` y `reels_bold` con `Segoe UI`, estilos por `TextOverlay`, conversión de color `#RRGGBB[AA]` → `&HAABBGGRR`, zonas seguras 9:16 y escapado de rutas Windows para el filtro `ass`).
- `src/videdit/media/preview.py` — Extracción de fotogramas de verificación (`render_preview_frame`) reutilizando el grafo de video + `.ass`.
- `tests/test_phase2_core.py` — Pruebas unitarias de transiciones, limpieza automática, timeline con solapamientos, `audio_track`, `text_track`, subtítulos, `.srt` y retrocompatibilidad Fase 1.
- `tests/test_ass_and_compiler_p2.py` — Pruebas unitarias del generador `.ass`, colores, zonas seguras Reels, escapado Windows, `xfade`/`acrossfade` y mezcla `amix`.
- `tests/test_integration_phase2.py` — Pruebas de integración multimedia reales con `ffmpeg`/`ffprobe` (transiciones con duración exacta, `audio_track`, textos/subtítulos `.ass` en 16:9 y 9:16, `render_preview_frame` y CLI ampliada).

### Archivos modificados
- `pyproject.toml`, `src/videdit/__init__.py` — Actualizar versión a `0.2.261226`.
- `src/videdit/models/presets.py` — Añadir `TransitionType`, `XFADE_MAP`, `TextPosition`, `SubtitleStylePreset`, `DEFAULT_FONT = "Segoe UI"` y constantes de zonas seguras.
- `src/videdit/models/project.py` — Añadir modelos tipados `Transition`, `AudioClip`, `TextStyle`, `TextOverlay`, `SubtitleItem`; actualizar `VideoClip` (`fade_in`, `fade_out`, `transition_out: Transition | None`), `SubtitlesConfig` y `Project` manteniendo 100% compatibilidad hacia atrás con Fase 1.
- `src/videdit/core/timeline.py` — Actualizar `compute_timeline` para descontar solapamientos de `transition_out` y exponer `transition_out` por slot.
- `src/videdit/core/editor.py` — Añadir:
  - Saneamiento automático de transiciones (`sanitize_transitions(project) -> list[str]`) invocado tras `trim_clip`, `split_clip`, `move_clip` y `remove_clip`.
  - Transiciones: `set_transition`, `remove_transition`.
  - Fades en `VideoClip`: ampliar `update_clip` con `fade_in`/`fade_out`.
  - Audio auxiliar: `add_audio_clip`, `update_audio_clip`, `remove_audio_clip`.
  - Textos: `add_text`, `update_text`, `remove_text`.
  - Subtítulos: `import_srt`, `export_srt`, `set_subtitles`, `add_subtitle`, `update_subtitle`, `remove_subtitle`, `set_subtitle_style`.
  - Actualizar `get_project_summary` para incluir transiciones, `audio_track`, `text_track` y `subtitles`.
- `src/videdit/media/compiler.py` — Compilar fades por clip, cadena mixta `xfade`/`acrossfade` + `concat` con `settb=AVTB`, mezcla de `audio_track` (`adelay` + `afade` + `amix=duration=first:normalize=0` + `atrim`), y capa `.ass` final con `fontsdir` opcional. Exponer helper reutilizable para el grafo de video (usado por `preview.py`).
- `src/videdit/media/renderer.py` — Generar `.ass` temporal (si hay textos o subtítulos `burn_in=True`), pasarlo al compilador y eliminarlo siempre en `finally`.
- `src/videdit/cli.py` — Añadir subcomandos `transition`, `audio`, `text`, `subtitle`, `fonts` y `preview`, además de mostrar avisos si se limpiaron transiciones al editar clips.

---

## 2. Detalle técnico por módulo

### 2.1 Modelos retrocompatibles (`src/videdit/models/`)
- `TransitionType(str, Enum)`:
  - `crossfade` → FFmpeg `fade`
  - `fade_black` → FFmpeg `fadeblack`
  - `slide_left` → `slideleft`, `slide_right` → `slideright`
  - `wipe_left` → `wipeleft`, `wipe_right` → `wiperight`
- `Transition(BaseModel)`: `type: TransitionType = TransitionType.CROSSFADE`, `duration: float = Field(default=0.4, ge=0.1, le=2.0)`.
- `VideoClip`: añade `fade_in: float = Field(default=0.0, ge=0.0)`, `fade_out: float = Field(default=0.0, ge=0.0)` y `transition_out: Transition | None = None`. Valida `fade_in + fade_out <= duration`.
- `AudioClip(BaseModel)`: `id`, `media_id`, `start_at: float = 0.0` (`>= 0`), `source_in: float = 0.0` (`>= 0`), `source_out: float` (`> source_in`), `volume: float = 0.2` (`0.0..2.0`), `muted: bool = False`, `fade_in: float = 0.0`, `fade_out: float = 0.0`.
- `TextPosition(str, Enum)`: `top_safe`, `center`, `bottom_safe`, `lower_third`, `custom`.
- `TextStyle(BaseModel)`: `font: str = "Segoe UI"`, `size: int | None = None`, `color: str = "#FFFFFF"`, `outline_color: str = "#000000"`, `outline_width: float = 3.0`, `bg_color: str | None = None`, `bold: bool = True`.
- `TextOverlay(BaseModel)`: `id`, `text` (no vacío), `start` (`>= 0`), `end` (`> start`), `position: TextPosition = TextPosition.TOP_SAFE`, `x: float | None = None` (`0..1`), `y: float | None = None` (`0..1`), `style: TextStyle = Field(default_factory=TextStyle)`.
- `SubtitleStylePreset(str, Enum)`: `youtube_classic`, `reels_bold`.
- `SubtitleItem(BaseModel)`: `id`, `start` (`>= 0`), `end` (`> start`), `text` (no vacío).
- `SubtitlesConfig`: `style_preset: SubtitleStylePreset = SubtitleStylePreset.YOUTUBE_CLASSIC`, `burn_in: bool = True`, `font: str | None = None`, `items: list[SubtitleItem] = Field(default_factory=list)`.

### 2.2 Timeline con solapamientos y limpieza automática (`timeline.py` / `editor.py`)
- En `compute_timeline`:
  - Clip 0 inicia en `0.0`.
  - Clip `i > 0` inicia en `prev_end - overlap`, donde `overlap = prev_clip.transition_out.duration` si existe, si no `0.0`.
  - `total_duration = slots[-1].timeline_end` (o `0.0` si vacío).
- `sanitize_transitions(project) -> list[str]`:
  - Recorre `video_track`:
    1. Si el último clip tiene `transition_out`, la limpia (`None`) y añade aviso.
    2. Para cada clip `i` con `transition_out`, verifica `t_out < clip_i.duration`, `t_out < clip_{i+1}.duration` y `t_in + t_out < clip_i.duration` (siendo `t_in` la transición del clip `i-1`); si falla, la limpia (`None`) y añade aviso en español.
- `set_transition(project, clip_id, transition_type, duration=0.4)`: valida estrictamente sin limpiar en silencio (lanza `TimelineError` claro si el clip es el último o no cabe en `clip_i` / `clip_{i+1}`).

### 2.3 Parser y exportador `.srt` (`src/videdit/core/srt.py`)
- `parse_srt(text: str) -> list[SubtitleItem]`:
  - Elimina BOM UTF-8 (`\ufeff`), normaliza `\r\n` → `\n`.
  - Separa bloques por líneas en blanco; ignora bloques vacíos.
  - Acepta con o sin índice numérico inicial; parsea `HH:MM:SS,mmm --> HH:MM:SS,mmm` (tolerando `.` o `,` en milisegundos).
  - Lanza `TimelineError` con el número de bloque si hay timestamp inválido o `end <= start`.
- `format_srt(items: list[SubtitleItem]) -> str`:
  - Ordena por `(start, end)`, numera desde `1` y formatea `HH:MM:SS,mmm --> HH:MM:SS,mmm`.

### 2.4 Generador `.ass`, fuentes y zonas seguras (`media/fonts.py` y `media/ass_generator.py`)
- **Fuentes (`fonts.py`):**
  - `DEFAULT_FONT = "Segoe UI"`.
  - Escanea fuentes del sistema Windows (`C:\Windows\Fonts` + `%LOCALAPPDATA%\Microsoft\Windows\Fonts`) y opcionalmente la carpeta `fonts/` local (del proyecto o del repositorio) para ofrecer un listado limpio de fuentes disponibles (`list_available_fonts`) y detectar `fonts_dir` si hay `.ttf`/`.otf` locales.
- **Zonas seguras (`ass_generator.py`):**
  - **Reels (`instagram_reels`, 1080x1920):**
    - `MarginL = 80`, `MarginR = 160` (~14.8% ≥ 14% para botones derechos).
    - `top_safe`: `y = 280` (~14.6% ≥ 12%), `Alignment = 8` (top-center desplazado hacia dentro de zona segura con `pos` centrado en la zona segura horizontal `x = 500` o con márgenes).
    - `center`: `x = 500`, `y = 920`, `Alignment = 5`.
    - `bottom_safe` / `lower_third`: `y = 1420` (margen inferior = 500px = 26% ≥ 22%), `Alignment = 2`.
    - Subtítulos `reels_bold`: `Segoe UI` negrita (`68px`), contorno negro (`Outline=5`, `Shadow=2`), `MarginL=80`, `MarginR=160`, `MarginV=460` (24% ≥ 22%).
  - **YouTube (`youtube_1080p`, 1920x1080):**
    - `top_safe`: `y = 100`, `center`: `y = 540`, `lower_third`: `y = 840`, `bottom_safe`: `y = 970`.
    - Subtítulos `youtube_classic`: `Segoe UI` (`52px`), caja semitransparente oscura (`BorderStyle=3`, `OutlineColour=&H80000000`, `Outline=10`), `MarginL=100`, `MarginR=100`, `MarginV=65`.
- **Escapado de texto y rutas:**
  - `hex_to_ass_color("#RRGGBB" | "#RRGGBBAA") -> "&HAABBGGRR"` (invirtiendo alpha CSS `FF=opaco` → ASS `00=opaco`).
  - `escape_ass_text(text)` escapa `\`, `{`, `}` y convierte `\n` en `\N`.
  - `escape_ffmpeg_filter_path(path)` convierte a POSIX `/`, escapa `:` → `\:` y `'` → `\'` para `ass='...'` en Windows.

### 2.5 Compilación FFmpeg y `render_preview_frame` (`compiler.py`, `renderer.py`, `preview.py`)
- **Video normalizado por clip:**
  - `trim=duration=...,setpts=PTS-STARTPTS` + fit (`cover`/`fit`/`blur_bg`) + fades opcionales (`fade=t=in/out`) + `fps={fps},setsar=1,format=yuv420p,settb=AVTB[v{i}]`.
- **Encadenamiento de clips:**
  - Sin transiciones: `concat=n={N}:v=1:a=1[vbase][abase]`.
  - Con transiciones: cadena secuencial usando `xfade=transition={xf}:duration={t}:offset={off}` + `acrossfade=d={t}:c1=tri:c2=tri` cuando hay `transition_out`, y `concat=n=2:v=1:a=1` en cortes secos intermedios; al final normalizar `[vbase]` con `fps={fps},format=yuv420p`.
- **Capa `.ass`:**
  - Si se proporciona `ass_path`: `[vbase]ass='<escaped_path>'[:fontsdir='<escaped_fonts>'][vout]`; si no, `[vbase]` pasa directo a `[vout]`.
- **Mezcla de `audio_track`:**
  - Por cada clip activo en `audio_track`: input `-ss ... -t ... -i ...`, filtro `atrim`, `asetpts`, `aformat=48000:stereo`, `volume`, `afade` in/out, `adelay` si `start_at > 0`.
  - `[abase][aux0]...amix=inputs={1+K}:duration=first:dropout_transition=0:normalize=0,atrim=duration={total_dur:.6f}[aout]`.
- **`render_preview_frame(project, project_path, at_seconds, output_path)`:**
  - Valida `0 <= at_seconds <= total_duration` (ajusta el extremo exacto `total_duration` a `max(0.0, total_duration - 1.0 / fps)`).
  - Compila el grafo de **solo video** (mismos inputs de video/imagen, `xfade`, `fade` y `.ass`), aplica `-map [vout] -ss {target:.6f} -frames:v 1` y guarda `.png`/`.jpg`, limpiando el `.ass` temporal en `finally`.

---

## 3. Plan de implementación y validación

1. **Paso 1:** Versionado `0.2.261226`, modelos tipados retrocompatibles (`presets.py`, `project.py`) y `core/srt.py`.
2. **Paso 2:** `core/timeline.py` con solapamientos y nuevas operaciones en `core/editor.py` (`transition`, `audio`, `text`, `subtitle`, saneamiento automático).
3. **Paso 3:** `media/fonts.py` y `media/ass_generator.py` (estilos `Segoe UI`, zonas seguras Reels/YouTube y escapado Windows).
4. **Paso 4:** Actualizar `media/compiler.py`, `media/renderer.py` e implementar `media/preview.py` (`render_preview_frame`).
5. **Paso 5:** Ampliar `cli.py` con `transition`, `audio`, `text`, `subtitle`, `fonts` y `preview`.
6. **Paso 6:** Escribir y ejecutar toda la suite (`uv run pytest -v`), generar y **revisar visualmente** fotogramas reales en 16:9 y 9:16 con `read_file`, redactar `VALIDATION.md` y actualizar `MEMORY.md` y `DEV_LOG.md`.
7. **Paso 7:** Solicitar aprobación del usuario para hacer commit en la rama `spec/002-fase2-transiciones-textos-subtitulos` y posterior merge + tag `v0.2.261226` en `main`.
