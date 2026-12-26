# Local Video Editor (`videdit`)

> **[Español](#español)** | **[English](#english)**

---

## Español

Editor de video sencillo, ligero y 100% local para uso personal, diseñado para producir videos simples de **YouTube (16:9)** e **Instagram Reels (9:16)** y ser operado directamente por **Google Antigravity** (mediante MCP) o desde terminal/UI ligera.

### Características actuales (Fase 1 completada)
- **Edición estrictamente no destructiva** basada en un archivo declarativo `project.json` validado con Pydantic v2 y guardado atómico.
- **Presets listos para usar:** `youtube_1080p` (`1920x1080`, 30/60 fps) e `instagram_reels` (`1080x1920`, 30/60 fps).
- **Inspección e importación de media (`ffprobe`):** soporte para videos (`.mp4`, `.mov`, `.mkv`, `.webm`), imágenes (`.png`, `.jpg`, `.webp`) y audio (`.mp3`, `.wav`, `.m4a`), sin duplicados y con rutas relativas dentro del proyecto / absolutas fuera.
- **Edición básica de clips:** añadir, recortar (`trim`), dividir (`split`), reordenar (`move`), actualizar encuadre/audio y eliminar.
- **Modos de encuadre:** `cover` (recorte centrado), `fit` (barras de relleno) y `blur_bg` (fondo desenfocado).
- **Renderizado MP4 (H.264 + AAC) con FFmpeg:** normalización automática de resolución, `fps`, `yuv420p` y audio homogéneo (incluyendo silencio sintético para clips mudos o imágenes) con perfiles `draft`, `standard` y `high`.

### Requisitos
- Python 3.11+ y [`uv`](https://docs.astral.sh/uv/)
- `ffmpeg` y `ffprobe` instalados en el sistema (en Windows: `winget install --id Gyan.FFmpeg -e`)

### Instalación y uso rápido
```bash
uv sync
uv run pytest -v
uv run videdit --help
```

Ejemplo de flujo básico por CLI:
```bash
uv run videdit init proyecto.json --preset instagram_reels
uv run videdit media add proyecto.json clips/intro.mp4
uv run videdit clip add proyecto.json m1 --in 0 --out 5 --fit cover
uv run videdit summary proyecto.json
uv run videdit render proyecto.json --out salida.mp4 --quality standard
```

### Hoja de ruta
- **Fase 1 (Completada):** Núcleo `project.json`, `ffprobe`, edición básica de clips, presets 16:9 / 9:16 y render MP4 por CLI.
- **Fase 2:** Transiciones (`xfade`/`acrossfade`), pista de audio auxiliar, textos, subtítulos (`.srt`/`.ass`) y extracción de frames de verificación.
- **Fase 3:** Plugin de Google Antigravity (Servidor MCP + Skill).
- **Fase 4:** Interfaz visual ligera (Timeline + Reproductor en Side Pane MCP App y navegador local).

Consulta `DESIGN.md` para la arquitectura completa.

### Licencia
Publicado en el dominio público bajo **The Unlicense** (ver [LICENSE](LICENSE)).

---

## English

A simple, lightweight, 100% local personal video editor designed for producing simple **YouTube (16:9)** and **Instagram Reels (9:16)** videos, built to be operated directly by **Google Antigravity** (via MCP) as well as through a local CLI / lightweight UI.

### Current Features (Phase 1 Completed)
- **Strictly non-destructive editing** backed by a declarative `project.json` validated with Pydantic v2 and atomic file writes.
- **Ready-to-use presets:** `youtube_1080p` (`1920x1080`, 30/60 fps) and `instagram_reels` (`1080x1920`, 30/60 fps).
- **Media inspection & import (`ffprobe`):** supports video (`.mp4`, `.mov`, `.mkv`, `.webm`), images (`.png`, `.jpg`, `.webp`), and audio (`.mp3`, `.wav`, `.m4a`), with deduplication and smart relative/absolute paths.
- **Basic clip editing:** add, trim, split, reorder (`move`), update framing/audio, and remove.
- **Framing modes:** `cover` (centered crop), `fit` (letterbox/pillarbox), and `blur_bg` (blurred background).
- **MP4 rendering (H.264 + AAC) via FFmpeg:** automatic normalization of resolution, `fps`, `yuv420p`, and stereo 48 kHz audio (including synthetic silence for muted clips or still images) with `draft`, `standard`, and `high` quality profiles.

### Requirements
- Python 3.11+ and [`uv`](https://docs.astral.sh/uv/)
- `ffmpeg` and `ffprobe` installed locally (on Windows: `winget install --id Gyan.FFmpeg -e`)

### Installation & Quick Start
```bash
uv sync
uv run pytest -v
uv run videdit --help
```

Basic CLI workflow example:
```bash
uv run videdit init project.json --preset instagram_reels
uv run videdit media add project.json clips/intro.mp4
uv run videdit clip add project.json m1 --in 0 --out 5 --fit cover
uv run videdit summary project.json
uv run videdit render project.json --out output.mp4 --quality standard
```

### Roadmap
- **Phase 1 (Completed):** `project.json` core, `ffprobe`, basic clip editing, 16:9 / 9:16 presets, and CLI MP4 rendering.
- **Phase 2:** Transitions (`xfade`/`acrossfade`), secondary audio track, text overlays, subtitles (`.srt`/`.ass`), and preview frame extraction.
- **Phase 3:** Google Antigravity Plugin (MCP Server + Skill).
- **Phase 4:** Lightweight visual UI (Timeline + Player as an MCP App Side Pane and local web app).

See `DESIGN.md` for the full architecture.

### License
Released into the public domain under **The Unlicense** (see [LICENSE](LICENSE)).
