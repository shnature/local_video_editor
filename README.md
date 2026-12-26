# Local Video Editor (`videdit`)

> **[Español](#español)** | **[English](#english)**

---

## Español

Editor de video sencillo, ligero y 100% local para uso personal, diseñado para producir videos simples de **YouTube (16:9)** e **Instagram Reels (9:16)**. Puede operarse directamente desde **Google Antigravity** (vía MCP y panel visual integrado), desde una **interfaz web ligera local** o desde la **línea de comandos (CLI)**.

### Características principales
- **Edición estrictamente no destructiva:** todos los cambios viven en un archivo `project.json` validado (Pydantic v2) con guardado atómico e historial `undo`/`redo`. Tus archivos originales nunca se modifican, mueven ni borran.
- **Presets y encuadres:** `youtube_1080p` (`1920x1080`, 30/60 fps) e `instagram_reels` (`1080x1920`, 30/60 fps), con adaptación automática `cover` (recorte centrado), `fit` (barras de relleno) y `blur_bg` (fondo desenfocado).
- **Clips, transiciones y audio:** importar video, imágenes y audio (`ffprobe`), recortar (`trim`), dividir (`split`), reordenar (`move`), fades (`fade_in`/`fade_out`), transiciones `xfade`/`acrossfade` (`crossfade`, `fade_black`, `slide_left`/`right`, `wipe_left`/`right`) con limpieza automática de transiciones inválidas, y pista secundaria `audio_track` para música de fondo o narración.
- **Textos, fuentes y subtítulos (`.srt` / `.ass`):** `Segoe UI` por defecto (+ catálogo de fuentes de Windows y carpeta `fonts/` para `.ttf`/`.otf` propios), zonas seguras automáticas para Instagram Reels (superior ≥ 12%, inferior ≥ 22%, derecha ≥ 14%), estilos `youtube_classic` y `reels_bold`, y extracción de fotogramas de verificación (`render_preview_frame`).
- **Productividad 100% local:** detección y corte automático de silencios (`silencedetect` de FFmpeg), transcripción automática local de subtítulos (`faster-whisper`) y plantillas de estilo globales reutilizables (`~/.videdit/templates.json`).
- **Interfaz visual ligera + Google Antigravity:** reproductor con overlays y guías de zonas seguras en vivo, línea de tiempo de 4 carriles e inspector contextual, usable tanto en el **Side Pane de Antigravity (MCP App)** como en tu navegador local (`127.0.0.1`) sincronizado en tiempo real por WebSocket.

---

### Requisitos e instalación

1. **Python 3.11+** y [`uv`](https://docs.astral.sh/uv/)
2. **FFmpeg y FFprobe** instalados en el sistema:
   ```powershell
   winget install --id Gyan.FFmpeg -e
   ```
3. **Instalar dependencias del proyecto:**
   ```powershell
   # Instalación estándar + soporte de auto-subtítulos locales (faster-whisper)
   uv sync --extra asr
   ```
   *(Si no necesitas auto-subtítulos locales, basta con `uv sync`.)*
4. **Verificar que todo funciona:**
   ```powershell
   uv run --no-sync pytest -v
   ```
   > **Nota en Windows:** cuando el servidor MCP (`videdit-mcp.exe`) está activo en Google Antigravity, usa `uv run --no-sync ...` desde la terminal para evitar que `uv` intente sobrescribir el `.exe` en uso.

---

### Modo 1: Uso con Google Antigravity (MCP + Side Pane en simultáneo)

#### 1. Instalar el plugin local
Ejecuta una sola vez:
```powershell
uv run --no-sync videdit install-plugin
```
Esto instala el paquete `local-video-editor` en `~/.gemini/config/plugins/local-video-editor/` con la ruta real de tu repositorio. Después actívalo en Antigravity desde **Customizations / Plugins**.

#### 2. Trabajar con Antigravity + interfaz visual a la vez
En cualquier conversación de Antigravity puedes pedir montajes en lenguaje natural, por ejemplo:
- *"Crea un Instagram Reel en `proyectos/demo/project.json` con los videos de `clips/`, recorta los silencios largos, añade transiciones crossfade de 0.3s, genera subtítulos automáticos estilo Reels y abre el editor visual."*
- *"Añade música de fondo `bgm.mp3` al 15% con fade out de 1 segundo y un título inicial que diga 'Mi setup 2026' en zona segura."*
- *"Verifica visualmente un fotograma en el segundo 2.0 y, si se ve bien, exporta el MP4 en calidad estándar."*
- *"Deshaz el último cambio."*

Cuando Antigravity llama a `open_editor_ui()`, se abre el reproductor + línea de tiempo directamente en el **Side Pane**:
- Cualquier ajuste que hagas tú en el panel se guarda inmediatamente en `project.json` y comparte la misma sesión e historial `undo`/`redo` con el agente.
- Cualquier edición que haga Antigravity se refleja automáticamente en el panel en vivo.

#### Herramientas MCP disponibles (46 herramientas)
- **Proyecto e historial:** `create_project`, `open_project`, `get_project_summary`, `set_project_preset`, `undo`, `redo`, `list_fonts`, `open_editor_ui`.
- **Media:** `inspect_media`, `import_media`, `list_media`.
- **Clips y silencios:** `add_clip`, `trim_clip`, `split_clip`, `move_clip`, `update_clip`, `remove_clip`, `detect_silences`, `remove_clip_silences`.
- **Transiciones:** `set_transition`, `remove_transition`.
- **Audio secundario:** `add_audio_clip`, `update_audio_clip`, `remove_audio_clip`, `list_audio_clips`.
- **Textos:** `add_text`, `update_text`, `remove_text`, `list_texts`.
- **Subtítulos:** `import_srt`, `export_srt`, `set_subtitles`, `add_subtitle`, `update_subtitle`, `remove_subtitle`, `set_subtitle_style`, `list_subtitles`, `auto_subtitles`.
- **Plantillas de estilo:** `save_style_template`, `list_style_templates`, `apply_style_template`, `delete_style_template`.
- **Previsualización y render:** `render_preview_frame`, `render_video` (síncrono o `background=True`), `get_render_status`.

---

### Modo 2: Interfaz visual en navegador local (`videdit ui`)

Ideal si prefieres trabajar a pantalla completa (y puedes seguir usando Antigravity en paralelo sobre el mismo `project.json`):

```powershell
uv run --no-sync videdit ui ruta/al/project.json
```
Opciones: `--host 127.0.0.1` (por defecto), `--port 8765`, `--no-open`.

**Qué incluye la interfaz:**
- **Barra superior:** cambio rápido entre **YouTube 16:9** y **Reels 9:16**, botones **Deshacer / Rehacer**, botón **Zonas seguras** (superpone guías visuales 12% / 22% / 14% en Reels) y botón **Exportar MP4** (con selector de calidad `draft`/`standard`/`high` y estado en vivo).
- **Reproductor central:** streaming HTTP `Range` instantáneo desde tus archivos locales, respetando `fit_mode` (`cover`/`fit`/`blur_bg`) y mostrando textos y subtítulos en tiempo real.
- **Línea de tiempo (4 carriles):** Video (con miniaturas e iconos de transición), Audio, Textos y Subtítulos; regla temporal clicable, Play/Pausa, zoom y botón **Dividir en cabezal**.
- **Inspector lateral:** edita al instante el bloque seleccionado y ofrece botones rápidos `+ Añadir texto` y `+ Añadir subtítulo`.
- **Sincronización en vivo:** el servidor vigila `project.json` y actualiza el navegador automáticamente por WebSocket cuando Antigravity o la CLI modifican el proyecto.

---

### Modo 3: Uso por línea de comandos (CLI `videdit`)

#### 1. Crear proyecto e importar media
```powershell
uv run --no-sync videdit init proyecto.json --preset instagram_reels --fps 30
uv run --no-sync videdit inspect clips/intro.mp4
uv run --no-sync videdit media add proyecto.json clips/intro.mp4
uv run --no-sync videdit media add proyecto.json clips/escena2.mp4
uv run --no-sync videdit media add proyecto.json audio/musica.mp3
uv run --no-sync videdit media list proyecto.json
```

#### 2. Editar clips, silencios y transiciones
```powershell
uv run --no-sync videdit clip add proyecto.json m1 --in 0.5 --out 8.0 --fit cover --fade-in 0.3
uv run --no-sync videdit clip add proyecto.json m2 --fit blur_bg --fade-out 0.3
uv run --no-sync videdit clip trim proyecto.json c1 --in 1.0 --out 7.5
uv run --no-sync videdit clip split proyecto.json c1 --at 3.0
uv run --no-sync videdit clip move proyecto.json c2 --to 0
uv run --no-sync videdit clip update proyecto.json c1 --volume 0.9

# Detectar y recortar silencios automáticamente
uv run --no-sync videdit silence detect clips/intro.mp4 --noise-db -35 --min-duration 0.6
uv run --no-sync videdit silence cut proyecto.json c1 --padding 0.12

# Añadir transición entre clips
uv run --no-sync videdit transition set proyecto.json c1 --type crossfade --duration 0.4
```

#### 3. Música de fondo, textos, fuentes y subtítulos
```powershell
# Pista de audio secundaria
uv run --no-sync videdit audio add proyecto.json m3 --start-at 0.0 --volume 0.15 --fade-in 0.5 --fade-out 1.0

# Fuentes disponibles (Windows + carpeta opcional 'fonts/' con .ttf/.otf)
uv run --no-sync videdit fonts --project proyecto.json

# Textos en pantalla
uv run --no-sync videdit text add proyecto.json --text "3 trucos rápidos" --start 0.2 --end 3.0 --position top_safe --bg-color "#000000BB"

# Subtítulos: importar .srt, generar automáticamente con faster-whisper o exportar .srt
uv run --no-sync videdit subtitle import proyecto.json subtitulos.srt
uv run --no-sync videdit subtitle auto proyecto.json --model small --language es
uv run --no-sync videdit subtitle style proyecto.json --preset reels_bold --burn-in
uv run --no-sync videdit subtitle export proyecto.json --out salida.srt
```

#### 4. Plantillas de estilo reutilizables (`~/.videdit/templates.json`)
```powershell
uv run --no-sync videdit template save proyecto.json mi-reel --description "Estilo Reels amarillo"
uv run --no-sync videdit template list
uv run --no-sync videdit template apply otro_proyecto.json mi-reel --apply-preset
uv run --no-sync videdit template delete mi-reel
```

#### 5. Resumen, fotograma de verificación y render final MP4
```powershell
uv run --no-sync videdit summary proyecto.json
uv run --no-sync videdit preview proyecto.json --at 1.5 --out check.png
uv run --no-sync videdit render proyecto.json --out video_final.mp4 --quality standard
```
Perfiles de calidad: `draft` (rápido), `standard` (equilibrado, por defecto) y `high` (máxima calidad).

### Licencia
Publicado en el dominio público bajo **The Unlicense** (ver [LICENSE](LICENSE)).

---

## English

A simple, lightweight, 100% local personal video editor designed for producing simple **YouTube (16:9)** and **Instagram Reels (9:16)** videos. It can be operated directly by **Google Antigravity** (via MCP and an embedded Side Pane UI), through a **lightweight local web UI**, or via the **CLI**.

### Key Features
- **Strictly non-destructive editing:** all edits live in a validated `project.json` (Pydantic v2) with atomic writes and `undo`/`redo` history. Your original media files are never modified, moved, or deleted.
- **Presets & framing:** `youtube_1080p` (`1920x1080`, 30/60 fps) and `instagram_reels` (`1080x1920`, 30/60 fps), with `cover` (centered crop), `fit` (letterbox/pillarbox), and `blur_bg` (blurred background).
- **Clips, transitions & audio:** inspect and import video/image/audio (`ffprobe`), `trim`, `split`, `move`, `fade_in`/`fade_out`, `xfade`/`acrossfade` transitions (`crossfade`, `fade_black`, `slide_left`/`right`, `wipe_left`/`right`) with automatic invalid-transition cleanup, plus a secondary `audio_track` for background music or voiceovers.
- **Text, fonts & subtitles (`.srt` / `.ass`):** `Segoe UI` default (+ Windows font catalog and optional `fonts/` folder for custom `.ttf`/`.otf`), automatic Instagram Reels safe zones (top ≥ 12%, bottom ≥ 22%, right ≥ 14%), `youtube_classic` and `reels_bold` presets, and `render_preview_frame`.
- **100% local productivity:** automatic silence detection & cutting (FFmpeg `silencedetect`), local auto-subtitles (`faster-whisper`), and global reusable style templates (`~/.videdit/templates.json`).
- **Lightweight visual UI + Google Antigravity:** live overlay & safe-zone player, 4-track timeline, and contextual inspector, usable both inside **Antigravity's Side Pane (MCP App)** and in your local browser (`127.0.0.1`) with real-time WebSocket sync.

---

### Requirements & Installation

1. **Python 3.11+** and [`uv`](https://docs.astral.sh/uv/)
2. **FFmpeg and FFprobe** installed locally:
   ```powershell
   winget install --id Gyan.FFmpeg -e
   ```
3. **Install dependencies:**
   ```powershell
   # Standard install + local auto-subtitles support (faster-whisper)
   uv sync --extra asr
   ```
   *(Run `uv sync` if you don't need local auto-subtitles.)*
4. **Run the test suite:**
   ```powershell
   uv run --no-sync pytest -v
   ```
   > **Windows note:** while the MCP server (`videdit-mcp.exe`) is running inside Google Antigravity, pass `--no-sync` to `uv run` in your terminal so `uv` does not attempt to overwrite the active `.exe`.

---

### Mode 1: Using with Google Antigravity (MCP + Side Pane Simultaneously)

#### 1. Install the local plugin
Run once:
```powershell
uv run --no-sync videdit install-plugin
```
This installs `local-video-editor` into `~/.gemini/config/plugins/local-video-editor/` pointing to your local repository. Enable it in Antigravity under **Customizations / Plugins**.

#### 2. Collaborative editing (Antigravity + Visual UI)
Ask Antigravity in natural language:
- *"Create an Instagram Reel at `projects/demo/project.json` from the clips in `clips/`, remove long silences, add 0.3s crossfades, generate Reels-style auto subtitles, and open the visual editor."*
- *"Add `bgm.mp3` at 15% volume with a 1s fade out and a top safe-zone title 'My 2026 Setup'."*
- *"Check a preview frame at 2.0s and, if it looks clean, export the final MP4."*
- *"Undo the last change."*

When Antigravity calls `open_editor_ui()`, the player and 4-track timeline open directly in the **Side Pane**, sharing the exact same live session and `undo`/`redo` history: manual UI edits persist immediately to `project.json`, and agent MCP edits refresh the panel in real time.

---

### Mode 2: Local Browser UI (`videdit ui`)

Launch the full-width visual editor in your local browser (also live-synced with Antigravity via WebSocket):
```powershell
uv run --no-sync videdit ui path/to/project.json
```
Options: `--host 127.0.0.1` (default), `--port 8765`, `--no-open`.

---

### Mode 3: Command-Line Interface (`videdit`)

```powershell
# 1. Create project & import media
uv run --no-sync videdit init project.json --preset instagram_reels --fps 30
uv run --no-sync videdit media add project.json clips/intro.mp4
uv run --no-sync videdit media add project.json audio/bgm.mp3

# 2. Edit clips, remove silences & add transitions
uv run --no-sync videdit clip add project.json m1 --in 0.5 --out 8.0 --fit cover
uv run --no-sync videdit silence cut project.json c1 --padding 0.12
uv run --no-sync videdit transition set project.json c1 --type crossfade --duration 0.4

# 3. Audio track, texts, auto-subtitles & templates
uv run --no-sync videdit audio add project.json m2 --start-at 0.0 --volume 0.15 --fade-out 1.0
uv run --no-sync videdit text add project.json --text "3 Quick Tips" --start 0.2 --end 3.0 --position top_safe --bg-color "#000000BB"
uv run --no-sync videdit subtitle auto project.json --model small --language en
uv run --no-sync videdit subtitle style project.json --preset reels_bold --burn-in
uv run --no-sync videdit template save project.json my-reel

# 4. Preview frame & export MP4 (draft | standard | high)
uv run --no-sync videdit summary project.json
uv run --no-sync videdit preview project.json --at 1.5 --out check.png
uv run --no-sync videdit render project.json --out final.mp4 --quality standard
```

### License
Released into the public domain under **The Unlicense** (see [LICENSE](LICENSE)).
