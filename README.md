# Local Video Editor (`videdit`)

> **[Español](#español)** | **[English](#english)**

---

## Español

Editor de video sencillo, ligero y 100% local para uso personal, diseñado para producir videos simples de **YouTube (16:9)** e **Instagram Reels (9:16)** y ser operado directamente por **Google Antigravity** (mediante MCP + MCP App en el Side Pane), desde navegador local o por CLI.

### Características (Fases 1–5 completadas — `v0.5.261226`)
- **Edición estrictamente no destructiva** basada en `project.json` (Pydantic v2, guardado atómico e historial `undo`/`redo`).
- **Presets y encuadres:** `youtube_1080p` (`1920x1080`) e `instagram_reels` (`1080x1920`) con modos `cover`, `fit` y `blur_bg`.
- **Clips y transiciones:** `add`, `trim`, `split`, `move`, `remove`, `fade_in`/`fade_out`, transiciones `xfade`/`acrossfade` (`crossfade`, `fade_black`, `slide`, `wipe`) con limpieza automática de transiciones inválidas y pista auxiliar `audio_track`.
- **Textos y subtítulos (`.srt` / `.ass`):** `Segoe UI` por defecto (+ catálogo de fuentes Windows y carpeta `fonts/`), zonas seguras automáticas para Reels 9:16, presets `youtube_classic` y `reels_bold`, y extracción de fotogramas de verificación (`render_preview_frame`).
- **Integración nativa con Google Antigravity:** plugin `local-video-editor` (46 herramientas MCP + `SKILL.md` + MCP App `open_editor_ui` en el Side Pane).
- **Interfaz visual ligera (`videdit ui`):** servidor FastAPI local (`127.0.0.1`) con streaming HTTP `Range`, miniaturas cacheadas, reproductor con overlays y zonas seguras en vivo, timeline de 4 carriles y sincronización WebSocket.
- **Productividad local (Fase 5):** detección y corte automático de silencios (`silencedetect`), auto-subtítulos locales (`faster-whisper`) y plantillas de estilo globales (`~/.videdit/templates.json`).

### Requisitos
- Python 3.11+ y [`uv`](https://docs.astral.sh/uv/)
- `ffmpeg` y `ffprobe` (en Windows: `winget install --id Gyan.FFmpeg -e`)
- Node.js 20+ solo si deseas recompilar la UI (`ui/`)

### Instalación y uso rápido
```bash
uv sync --extra asr
uv run --no-sync pytest -v
uv run --no-sync videdit install-plugin   # Instala el plugin en Google Antigravity
uv run --no-sync videdit ui proyecto.json # Abre el editor visual en el navegador local
```

### Licencia
Publicado en el dominio público bajo **The Unlicense** (ver [LICENSE](LICENSE)).

---

## English

A simple, lightweight, 100% local personal video editor designed for **YouTube (16:9)** and **Instagram Reels (9:16)**, built to be operated directly by **Google Antigravity** (via MCP + Side Pane MCP App), a local browser UI, or CLI.

### Features (Phases 1–5 Completed — `v0.5.261226`)
- **Strictly non-destructive editing** backed by `project.json` (Pydantic v2, atomic writes, and `undo`/`redo` history).
- **Presets & framing:** `youtube_1080p` (`1920x1080`) and `instagram_reels` (`1080x1920`) with `cover`, `fit`, and `blur_bg`.
- **Clips & transitions:** `add`, `trim`, `split`, `move`, `remove`, `fade_in`/`fade_out`, `xfade`/`acrossfade` transitions (`crossfade`, `fade_black`, `slide`, `wipe`) with automatic invalid-transition cleanup, plus secondary `audio_track`.
- **Text & subtitles (`.srt` / `.ass`):** `Segoe UI` default (+ Windows font catalog and custom `fonts/` folder), automatic Instagram Reels safe zones, `youtube_classic` / `reels_bold` presets, and `render_preview_frame`.
- **Native Google Antigravity integration:** `local-video-editor` plugin (46 MCP tools + `SKILL.md` + `open_editor_ui` Side Pane MCP App).
- **Lightweight visual UI (`videdit ui`):** local FastAPI server (`127.0.0.1`) with HTTP `Range` streaming, cached thumbnails, live overlay/safe-zone player, 4-track timeline, and WebSocket sync.
- **Local productivity (Phase 5):** automatic silence detection/cutting (`silencedetect`), local auto-subtitles (`faster-whisper`), and reusable global style templates (`~/.videdit/templates.json`).

### Requirements
- Python 3.11+ and [`uv`](https://docs.astral.sh/uv/)
- `ffmpeg` and `ffprobe` (on Windows: `winget install --id Gyan.FFmpeg -e`)
- Node.js 20+ only if rebuilding the UI (`ui/`)

### Installation & Quick Start
```bash
uv sync --extra asr
uv run --no-sync pytest -v
uv run --no-sync videdit install-plugin  # Installs the plugin into Google Antigravity
uv run --no-sync videdit ui project.json # Opens the visual editor in your local browser
```

### License
Released into the public domain under **The Unlicense** (see [LICENSE](LICENSE)).
