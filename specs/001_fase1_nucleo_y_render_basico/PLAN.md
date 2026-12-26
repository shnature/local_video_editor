# PLAN — Spec 001 (Fase 1: Núcleo y Render Básico)

Plan técnico detallado para implementar y validar todos los requisitos (**RF-1** a **RF-19**) definidos en `specs/001_fase1_nucleo_y_render_basico/spec.md`.

---

## 1. Preparación del entorno y dependencias
1. Instalar `ffmpeg` y `ffprobe` en Windows mediante `winget install --id Gyan.FFmpeg -e`.
2. Inicializar el proyecto Python con `uv` y `pyproject.toml`:
   - `requires-python = ">=3.11"`
   - Dependencia de runtime: `pydantic>=2.0`
   - Dependencia de desarrollo: `pytest>=8.0`
   - Punto de entrada CLI: `videdit = "videdit.cli:main"`
   - Paquete bajo `src/videdit` (usando `hatchling` o `setuptools` ligero).
3. Crear `.gitignore` para excluir `.venv/`, `__pycache__/`, `.pytest_cache/`, `projects/` y archivos `.mp4` temporales.

---

## 2. Arquitectura de archivos y módulos

```text
VideoEditor/
├── pyproject.toml
├── .gitignore
├── src/
│   └── videdit/
│       ├── __init__.py
│       ├── exceptions.py          # Excepciones de dominio con mensajes claros en español
│       ├── models/
│       │   ├── __init__.py
│       │   ├── presets.py         # Presets (youtube_1080p, instagram_reels), FitMode, RenderQuality
│       │   └── project.py         # Esquemas Pydantic v2 para project.json
│       ├── core/
│       │   ├── __init__.py
│       │   ├── storage.py         # Carga, guardado atómico y rutas relativas/absolutas
│       │   ├── timeline.py        # Cálculo de intervalos [start, end] y duración total
│       │   └── editor.py          # Operaciones de proyecto, media y clips
│       ├── media/
│       │   ├── __init__.py
│       │   ├── binaries.py        # Resolución segura de ffmpeg/ffprobe en Windows
│       │   ├── probe.py           # Inspección de media vía ffprobe (JSON)
│       │   ├── compiler.py        # Compilación de Project -> comando ffmpeg + filter_complex
│       │   └── renderer.py        # Ejecución controlada de ffmpeg y validación de salida
│       └── cli.py                 # CLI en español (videdit) con argparse
└── tests/
    ├── test_models.py
    ├── test_editor.py
    ├── test_compiler.py
    ├── test_integration_render.py
    └── test_cli.py
```

---

## 3. Detalle técnico por componente

### 3.1 Excepciones (`src/videdit/exceptions.py`)
- `VidEditError(Exception)` (base)
  - `ProjectError` (carga/guardado/validación de `project.json`)
  - `MediaError` (archivo inexistente, formato no soportado, error de `ffprobe`)
  - `TimelineError` (IDs inexistentes, rangos inválidos, `split` fuera de rango, índices inválidos)
  - `RenderError` (proyecto vacío, media faltante, conflicto salida=entrada, fallo de `ffmpeg`)
  - `BinaryNotFoundError` (`ffmpeg` o `ffprobe` no encontrados)

### 3.2 Modelos y Presets (`src/videdit/models/`)
- `presets.py`:
  - `ProjectPreset(str, Enum)`: `youtube_1080p` (`1920x1080`), `instagram_reels` (`1080x1920`).
  - `FitMode(str, Enum)`: `cover`, `fit`, `blur_bg`.
  - `RenderQuality(str, Enum)`:
    - `draft`: `preset="ultrafast"`, `crf=28`, `audio_bitrate="128k"`
    - `standard`: `preset="medium"`, `crf=20`, `audio_bitrate="192k"`
    - `high`: `preset="slow"`, `crf=16`, `audio_bitrate="256k"`
  - `MediaType(str, Enum)`: `video`, `image`, `audio`.
  - Extensiones soportadas mapeadas por tipo (`.mp4`, `.mov`, `.mkv`, `.webm`; `.png`, `.jpg`, `.jpeg`, `.webp`; `.mp3`, `.wav`, `.m4a`).
- `project.py`:
  - `ProjectSettings`: `preset`, `width` (>0), `height` (>0), `fps` (permitido `30` o `60`, por defecto `30`), `background_color` (`#000000`).
  - `MediaAsset`: `path: str`, `type: MediaType`, `duration: float | None`, `width: int | None`, `height: int | None`, `fps: float | None`, `has_audio: bool = False`, `rotation: int = 0`.
  - `VideoClip`: `id: str`, `media_id: str`, `source_in: float` (>=0), `source_out: float` (> `source_in`), `fit_mode: FitMode = FitMode.COVER`, `volume: float = 1.0` (`0.0..2.0`), `muted: bool = False`, `transition_out: dict | None = None` (campo reservado para compatibilidad con Fase 2).
  - `SubtitlesConfig`: `style_preset: str = "youtube_classic"`, `burn_in: bool = True`, `items: list[dict] = Field(default_factory=list)`.
  - `Project`: `version: str = "1.0"`, `name: str`, `settings: ProjectSettings`, `media: dict[str, MediaAsset]`, `video_track: list[VideoClip]`, `audio_track: list[dict]`, `text_track: list[dict]`, `subtitles: SubtitlesConfig`.

### 3.3 Persistencia y rutas (`src/videdit/core/storage.py`)
- `format_media_path(media_path: Path, project_path: Path) -> str`:
  - Resuelve ambos con `.resolve()`.
  - Si `media_path` está dentro de `project_path.parent` (`is_relative_to`), devuelve la ruta relativa en formato POSIX (`/`), portable y limpia.
  - Si está fuera, devuelve la ruta absoluta normalizada (`str(resolved)`).
- `resolve_media_path(stored_path: str, project_path: Path) -> Path`:
  - Si `Path(stored_path).is_absolute()`, lo devuelve resuelto; si es relativa, la resuelve respecto a `project_path.parent`.
- `load_project(project_path: Path) -> Project`:
  - Lee UTF-8, valida con `Project.model_validate_json(...)` y convierte errores de JSON/Pydantic en `ProjectError` claro en español.
- `save_project(project: Project, project_path: Path) -> None`:
  - Crea directorio padre si hace falta, escribe JSON formateado (`indent=2`, `ensure_ascii=False`) en archivo temporal en el mismo directorio y reemplaza atómicamente con `os.replace`.

### 3.4 Motor de edición y Timeline (`src/videdit/core/timeline.py` y `editor.py`)
- `timeline.py`:
  - `ClipTiming` (dataclass): `index`, `clip_id`, `media_id`, `source_in`, `source_out`, `duration`, `timeline_start`, `timeline_end`, `fit_mode`, `volume`, `muted`.
  - `compute_timeline(project: Project) -> tuple[list[ClipTiming], float]`: acumula duraciones `source_out - source_in` en orden.
- `editor.py`:
  - `create_project(project_path, preset, name=None, fps=30) -> Project`
  - `set_project_preset(project, preset, fps=None) -> Project`
  - `import_media(project, project_path, media_path) -> tuple[str, MediaAsset, bool]` (devuelve `(media_id, asset, created)`, deduplicando por ruta resuelta).
  - `add_clip(project, media_id, source_in=0.0, source_out=None, duration=None, fit_mode=FitMode.COVER, volume=1.0, muted=False, index=None) -> VideoClip`:
    - Videos: `source_out` por defecto `media.duration`; valida `0 <= source_in < source_out <= media.duration`.
    - Imágenes: `source_in=0.0`, `source_out = duration or 3.0`; valida duración > 0.
    - Rechaza `MediaType.AUDIO` para `video_track`.
  - `trim_clip(project, clip_id, source_in=None, source_out=None) -> VideoClip`
  - `split_clip(project, clip_id, at_seconds) -> tuple[VideoClip, VideoClip]`
  - `move_clip(project, clip_id, to_index) -> list[VideoClip]`
  - `remove_clip(project, clip_id) -> VideoClip`
  - `update_clip(project, clip_id, fit_mode=None, volume=None, muted=None) -> VideoClip`
  - `get_project_summary(project) -> dict`

### 3.5 Binarios y `ffprobe` (`src/videdit/media/binaries.py` y `probe.py`)
- `binaries.py`:
  - `find_binary(name: "ffmpeg" | "ffprobe") -> Path`:
    1. Variable de entorno `FFMPEG_PATH` / `FFPROBE_PATH` si está definida.
    2. `shutil.which(name)`.
    3. Fallback en rutas comunes de instalación de WinGet en Windows (`%LOCALAPPDATA%/Microsoft/WinGet/Packages/*FFmpeg*/.../bin/`), útil si la terminal actual aún no recargó el `PATH`.
    4. Si no aparece, lanza `BinaryNotFoundError` con instrucciones claras en español.
- `probe.py`:
  - `probe_media(file_path: Path) -> MediaAsset`:
    - Valida existencia y extensión soportada.
    - Ejecuta `ffprobe -v error -print_format json -show_format -show_streams <path>` (`shell=False`).
    - Determina tipo (`image` si extensión es de imagen; `audio` si solo hay stream de audio; `video` si hay stream de video).
    - Extrae `width`, `height`, `fps` (parseando fracción `"num/den"` de forma segura), `duration`, `has_audio` y `rotation` (revisando `tags.rotate` y `side_data_list` `rotation`).
    - Nota sobre rotación: si `abs(rotation) in (90, 270)`, expone las dimensiones efectivas tras autorotación para que los metadatos coincidan con lo que ve el usuario.

### 3.6 Compilador FFmpeg y Renderer (`src/videdit/media/compiler.py` y `renderer.py`)
- `compiler.py`:
  - `build_render_command(project, project_path, output_path, quality=RenderQuality.STANDARD, ffmpeg_bin=None) -> list[str]`
  - Validaciones previas:
    - `project.video_track` no vacío (`RenderError`).
    - Cada `clip.media_id` existe en `project.media` y su archivo existe en disco (`RenderError`).
    - `output_path.resolve()` no coincide con ningún archivo de entrada (`RenderError` no destructivo).
  - Construcción de entradas y `filter_complex` por clip `i`:
    - **Video:** entrada `-ss {source_in:.6f} -t {dur:.6f} -i {path}`.
    - **Imagen:** entrada `-loop 1 -t {dur:.6f} -i {path}`.
    - **Filtro de video `[v{i}]`:**
      - `trim=duration={dur:.6f},setpts=PTS-STARTPTS`
      - `cover`: `scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H}`
      - `fit`: `scale={W}:{H}:force_original_aspect_ratio=decrease,pad={W}:{H}:(ow-iw)/2:(oh-ih)/2:color={bg}`
      - `blur_bg`: `split=2[bg{i}][fg{i}]; [bg{i}]scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},gblur=sigma=25[bgb{i}]; [fg{i}]scale={W}:{H}:force_original_aspect_ratio=decrease[fgs{i}]; [bgb{i}][fgs{i}]overlay=(W-w)/2:(H-h)/2`
      - Normalización final común: `setsar=1,fps={fps},format=yuv420p`
    - **Filtro de audio `[a{i}]`:**
      - Con audio activo (`media.type == "video"` y `media.has_audio` y `not clip.muted` y `clip.volume > 0`):
        `[{i}:a]atrim=duration={dur:.6f},asetpts=PTS-STARTPTS,aformat=sample_rates=48000:channel_layouts=stereo,volume={vol:.4f},apad=whole_dur={dur:.6f},atrim=duration={dur:.6f}[a{i}]`
      - Sin audio / imagen / mudo / `volume == 0`:
        `anullsrc=r=48000:cl=stereo:d={dur:.6f}[a{i}]`
    - **Concatenación:**
      - `[v0][a0][v1][a1]...concat=n={N}:v=1:a=1[vout][aout]`
    - **Salida MP4:**
      - `-map [vout] -map [aout] -c:v libx264 -preset {q.preset} -crf {q.crf} -pix_fmt yuv420p -c:a aac -b:a {q.audio_bitrate} -movflags +faststart -y {output_path}`
- `renderer.py`:
  - `render_project(project, project_path, output_path, quality=RenderQuality.STANDARD) -> RenderResult`:
    - Crea `output_path.parent` si no existe.
    - Ejecuta FFmpeg (`subprocess.run(..., capture_output=True, text=True, encoding="utf-8", errors="replace", shell=False)`).
    - Si `returncode != 0`, lanza `RenderError` con las últimas líneas relevantes de stderr.

### 3.7 CLI (`src/videdit/cli.py`)
Subcomandos con `argparse` en español:
- `videdit init <proyecto.json> --preset <youtube_1080p|instagram_reels> [--fps 30|60] [--name <nombre>]`
- `videdit preset <proyecto.json> --preset <youtube_1080p|instagram_reels> [--fps 30|60]`
- `videdit inspect <archivo>`
- `videdit media add <proyecto.json> <archivo>`
- `videdit media list <proyecto.json>`
- `videdit clip add <proyecto.json> <media_id> [--in S] [--out S] [--duration S] [--fit cover|fit|blur_bg] [--volume V] [--muted] [--index I]`
- `videdit clip trim <proyecto.json> <clip_id> [--in S] [--out S]`
- `videdit clip split <proyecto.json> <clip_id> --at S`
- `videdit clip move <proyecto.json> <clip_id> --to I`
- `videdit clip update <proyecto.json> <clip_id> [--fit cover|fit|blur_bg] [--volume V] [--muted|--unmuted]`
- `videdit clip remove <proyecto.json> <clip_id>`
- `videdit summary <proyecto.json>`
- `videdit render <proyecto.json> --out <salida.mp4> [--quality draft|standard|high]`

---

## 4. Plan de pasos de implementación y validación

1. **Paso 1 — Entorno:** Confirmar instalación de `ffmpeg`/`ffprobe`, crear `pyproject.toml`, `.gitignore` y sincronizar dependencias con `uv sync`.
2. **Paso 2 — Modelo y persistencia:** Implementar `exceptions.py`, `models/` y `core/storage.py`. Escribir `tests/test_models.py`.
3. **Paso 3 — Núcleo de edición y `ffprobe`:** Implementar `media/binaries.py`, `media/probe.py`, `core/timeline.py` y `core/editor.py`. Escribir `tests/test_editor.py`.
4. **Paso 4 — Compilador FFmpeg y Renderer:** Implementar `media/compiler.py` y `media/renderer.py`. Escribir `tests/test_compiler.py` y `tests/test_integration_render.py`.
5. **Paso 5 — CLI:** Implementar `cli.py` y escribir `tests/test_cli.py`.
6. **Paso 6 — Validación completa:**
   - Ejecutar `uv run pytest -v`.
   - Ejecutar demo manual completa de CLI generando un `.mp4` 16:9 y otro 9:16 con clips sintéticos (incluyendo espacios en rutas de Windows) y verificar metadatos con `ffprobe`.
   - Guardar resultados en `specs/001_fase1_nucleo_y_render_basico/VALIDATION.md` y actualizar `MEMORY.md` y `DEV_LOG.md`.
