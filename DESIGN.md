# Documento de Diseño: Editor de Video Local para Google Antigravity

## 1. Visión y Principios de Diseño

El objetivo es construir un **editor de video sencillo, ligero, 100% local y de uso personal**, pensado específicamente para producir videos simples de **YouTube (16:9)** e **Instagram Reels (9:16)**, con la particularidad de poder ser **operado directamente por Google Antigravity** y, al mismo tiempo, revisado o ajustado visualmente por el usuario.

### Principios clave
1. **AI-First (Nativo para Antigravity):** En lugar de depender de automatización frágil sobre una interfaz gráfica pesada, el editor expone operaciones semánticas y deterministas mediante un **Servidor MCP** y un **archivo de proyecto declarativo (`project.json`)**. Antigravity puede montar, cortar, añadir textos/subtítulos, inspeccionar fotogramas y renderizar de forma directa.
2. **Ligero y Local:** Sin Electron, sin cuentas en la nube, sin dependencias pesadas. Todo el procesamiento multimedia se delega a **FFmpeg / FFprobe**, y los archivos permanecen en disco local.
3. **Edición No Destructiva:** Los archivos originales nunca se modifican. Todas las ediciones (cortes, orden, transiciones, textos, subtítulos) se guardan en un documento JSON versionable y reversible.
4. **Híbrido (Agente + Humano):** Antigravity puede realizar el montaje inicial o ediciones por instrucciones en lenguaje natural, y el usuario puede previsualizar el resultado y hacer ajustes finos desde una interfaz ligera integrada en el **Side Pane de Antigravity (MCP App)** o en el navegador local.

---

## 2. Alcance Funcional (MVP)

### Funciones incluidas
- **Gestión de proyectos y presets:**
  - **YouTube Horizontal:** `1920x1080` (16:9), 30/60 fps.
  - **Instagram Reels / Shorts:** `1080x1920` (9:16), 30/60 fps.
  - **Adaptación de encuadre:** recorte centrado (*cover/crop*), ajuste con barras (*fit/letterbox*) o fondo desenfocado (*blur background*) cuando un clip no coincide con la relación de aspecto del proyecto.
- **Importación e inspección de media:**
  - Videos (`.mp4`, `.mov`, `.mkv`, `.webm`), audio (`.mp3`, `.wav`, `.m4a`) e imágenes estáticas (`.png`, `.jpg`, `.webp`).
  - Extracción automática de metadatos (duración, resolución, fps, pistas de audio) y miniaturas.
- **Edición básica de clips:**
  - Recortar inicio y fin (*trim* `in`/`out`).
  - Dividir un clip en un punto de tiempo (*split*).
  - Eliminar, duplicar y reordenar clips en la línea de tiempo.
  - Control básico de audio por clip (volumen, silenciar, fade in/out de audio) y pista secundaria para música de fondo.
- **Transiciones sencillas:**
  - Entre clips: *crossfade* (disolución), *fade to black*, *slide* (deslizamiento lateral) y *wipe*, con duración configurable (p. ej., `0.3s`–`1.0s`).
  - Entrada y salida de video/audio (*fade in / fade out*).
- **Textos y títulos en pantalla:**
  - Overlays de texto con posición (presets como superior, centro, tercio inferior o coordenadas relativas), tipografía, tamaño, color, contorno/sombra, caja de fondo opcional y tiempo de aparición/desaparición.
  - Guías visuales de **zonas seguras** (*safe zones*) para Reels (evitando solaparse con los botones de Instagram).
- **Subtítulos:**
  - Importar y exportar archivos `.srt`.
  - Crear, editar o eliminar bloques de subtítulos directamente desde Antigravity o la UI.
  - Estilos predefinidos: **Clásico YouTube** (inferior con fondo semitransparente) y **Estilo Reels** (centrado, tipografía gruesa con contorno y alto contraste).
  - Quemado de subtítulos en video (*hardsub*) o exportación paralela del `.srt`.
- **Previsualización y exportación:**
  - Extracción rápida de fotogramas de comprobación (para que tanto el usuario como Antigravity verifiquen visualmente encuadres, textos y subtítulos).
  - Renderizado final en `.mp4` (H.264 + AAC) con perfiles de calidad (Borrador rápido / Estándar / Alta calidad) y soporte opcional de aceleración por hardware (NVENC / QSV / AMF con fallback automático a CPU).

### Fuera de alcance en el MVP (para mantener la simplicidad)
- Efectos visuales complejos (chroma key, máscaras, tracking de movimiento, 3D).
- Animaciones por keyframes complejos o edición multicámara.
- Corrección de color avanzada (curvas, LUTs complejos, scopes).
- Mezcla de audio multipista avanzada (VSTs, ecualización paramétrica).

---

## 3. Arquitectura General

El sistema sigue una arquitectura **desacoplada y centrada en el modelo de proyecto (`project.json`)**. Tanto Google Antigravity (vía MCP) como el usuario (vía UI web / Side Pane o CLI) actúan sobre el mismo motor lógico y el mismo archivo de proyecto.

```mermaid
flowchart TB
    subgraph Interfaces ["Interfaces de Control"]
        AGY["Google Antigravity\n(Agente IA)"]
        UI["UI Ligera: Timeline + Player\n(MCP App Side Pane / Navegador)"]
        CLI["CLI Local\n(Terminal / Scripts)"]
    end

    subgraph Integration ["Capa de Integración"]
        MCP["Servidor MCP + Skill\n(Plugin de Antigravity)"]
        HTTP["Servidor Local HTTP/WS\n(Streaming Range + Sync UI)"]
    end

    subgraph Core ["Núcleo del Editor (Local)"]
        OPS["Motor de Edición\n(Operaciones, Validación, Undo/Redo)"]
        MODEL["Modelo de Proyecto\n(project.json)"]
        COMP["Compilador de Timeline\n(Grafo -> FFmpeg filter_complex + ASS)"]
    end

    subgraph Media ["Motor Multimedia"]
        FFMPEG["FFmpeg / FFprobe"]
        CACHE["Caché Local\n(Thumbnails, Frames, Proxies)"]
        FS["Archivos Locales\n(Media Entrada / Video Exportado)"]
    end

    AGY <--> MCP
    UI <--> MCP
    UI <--> HTTP
    CLI --> OPS
    MCP --> OPS
    HTTP --> OPS
    HTTP <--> CACHE
    HTTP <--> FS

    OPS <--> MODEL
    OPS --> COMP
    COMP --> FFMPEG
    FFMPEG <--> FS
    FFMPEG --> CACHE
```

---

## 4. Componentes del Programa

### C1. Modelo de Proyecto y Persistencia (`project.json`)
Es la **única fuente de verdad** del editor. Se almacena como un archivo JSON legible y validado con esquemas estrictos (por ejemplo, Pydantic).

**Responsabilidades:**
- Definir configuración del lienzo (resolución, fps, preset YouTube/Reels, color de fondo).
- Mantener el inventario de assets importados (`media`) con sus rutas locales y metadatos cacheados.
- Representar una línea de tiempo sencilla y fija de **4 pistas lógicas**:
  1. `video_track`: secuencia principal de clips de video/imagen y transiciones entre ellos.
  2. `audio_track`: pista auxiliar para música de fondo o narración independiente.
  3. `text_track`: capa de textos/títulos posicionados por tiempo.
  4. `subtitles`: lista de bloques cronometrados + estilo global de subtítulos.
- Gestionar historial simple de deshacer/rehacer (*undo/redo*) mediante snapshots ligeros del estado JSON.

**Ejemplo simplificado de `project.json`:**
```json
{
  "version": "1.0",
  "name": "reel_receta_rapida",
  "settings": {
    "preset": "instagram_reels",
    "width": 1080,
    "height": 1920,
    "fps": 30
  },
  "media": {
    "m1": { "path": "clips/intro.mp4", "type": "video", "duration": 18.4, "width": 1920, "height": 1080 },
    "m2": { "path": "audio/bgm.mp3", "type": "audio", "duration": 95.0 }
  },
  "video_track": [
    {
      "id": "c1",
      "media_id": "m1",
      "source_in": 2.0,
      "source_out": 8.5,
      "fit_mode": "cover",
      "volume": 1.0,
      "transition_out": { "type": "crossfade", "duration": 0.4 }
    }
  ],
  "audio_track": [
    { "id": "a1", "media_id": "m2", "start_at": 0.0, "source_in": 0.0, "source_out": 20.0, "volume": 0.15 }
  ],
  "text_track": [
    {
      "id": "t1",
      "text": "3 trucos en 30 segundos",
      "start": 0.5,
      "end": 3.5,
      "position": "top_safe",
      "style": { "font": "Montserrat", "size": 64, "color": "#FFFFFF", "bg_color": "#000000AA" }
    }
  ],
  "subtitles": {
    "style_preset": "reels_bold",
    "burn_in": true,
    "items": [
      { "id": "s1", "start": 0.2, "end": 2.1, "text": "Hoy te muestro cómo hacerlo fácil." }
    ]
  }
}
```

---

### C2. Motor de Edición (Core Engine)
Capa de lógica de negocio pura, independiente de la interfaz.

**Responsabilidades:**
- Ejecutar todas las mutaciones del proyecto de forma atómica y validada (evitar recortes fuera de duración, transiciones más largas que el clip, solapamientos inválidos).
- Calcular automáticamente tiempos absolutos de la línea de tiempo (teniendo en cuenta el solapamiento que introducen las transiciones tipo `xfade`).
- Importar/exportar subtítulos `.srt` y sincronizarlos con `subtitles.items`.
- Emitir eventos de actualización cuando el proyecto cambia (para refrescar la UI en tiempo real cuando Antigravity realiza una edición).

---

### C3. Motor Multimedia y Compilador de Render (FFmpeg Pipeline)
Traduce el `project.json` en comandos FFmpeg optimizados y gestiona operaciones de inspección.

**Submódulos:**
1. **Media Inspector (`ffprobe`):** Extrae duración, dimensiones, rotación (importante en videos grabados en móvil), fps, streams de audio y genera huellas para evitar duplicados.
2. **Generador de Previews y Caché:**
   - Genera miniaturas (thumbnails) por clip para la línea de tiempo.
   - Permite renderizar un **fotograma exacto** en un timestamp dado (`extract_frame`) aplicando encuadre, textos y subtítulos, de modo que Antigravity pueda leer la imagen y verificar visualmente que nada está cortado o ilegible.
   - Genera previews ligeros de baja resolución cuando se quiere revisar un tramo con transiciones.
3. **Generador de Subtítulos y Textos en formato ASS (`.ass`):**
   - Convierte tanto `subtitles` como `text_track` a un archivo temporal **Advanced SubStation Alpha (`.ass`)** antes de renderizar.
   - *Por qué ASS en lugar de encadenar múltiples filtros `drawtext`:* evita problemas de escapado de caracteres y rutas en Windows, garantiza tipografía consistente, saltos de línea automáticos, bordes, sombras y cajas de fondo limpias, y se aplica en una sola pasada con el filtro `ass` de FFmpeg.
4. **Compilador de Grafo (`filter_complex`):**
   - Normaliza cada clip al tamaño, relación de aspecto (`cover`/`fit`/`blur_bg`), fps y formato de píxel del proyecto.
   - Aplica recortes (`trim` / `atrim`), volumen y fades de audio.
   - Encadena transiciones con `xfade` (video) y `acrossfade` (audio).
   - Mezcla la pista de audio principal con la música de fondo (`amix` con *ducking* opcional).
   - Quema la capa `.ass` de textos y subtítulos y codifica el MP4 final reportando progreso porcentual.

---

### C4. Integración Nativa con Google Antigravity (Plugin)
Empaquetado como un plugin local de Antigravity (`plugin.json` + `mcp_config.json` + `skills/`), lo que permite usar el editor directamente desde cualquier conversación.

#### 1. Servidor MCP (Herramientas expuestas a Antigravity)
Las herramientas se diseñan con nombres claros, parámetros simples y respuestas concisas (incluyendo un resumen actualizado de la línea de tiempo):

| Categoría | Herramientas MCP |
| :--- | :--- |
| **Proyecto** | `create_project`, `open_project`, `get_project_summary`, `set_project_preset`, `undo`, `redo` |
| **Media** | `import_media`, `list_media`, `inspect_media` |
| **Clips** | `add_clip`, `trim_clip`, `split_clip`, `move_clip`, `remove_clip`, `set_clip_audio`, `set_clip_framing` |
| **Audio extra** | `add_audio_track_clip`, `update_audio_track_clip`, `remove_audio_track_clip` |
| **Transiciones** | `set_transition`, `remove_transition` |
| **Textos** | `add_text`, `update_text`, `remove_text` |
| **Subtítulos** | `import_srt`, `export_srt`, `set_subtitles`, `update_subtitle_item`, `set_subtitle_style` |
| **Inspección y Render** | `render_preview_frame`, `render_video`, `get_render_status`, `open_editor_ui` |

#### 2. Skill de Antigravity (`SKILL.md`)
Instrucciones especializadas que enseñan al agente a editar con buen criterio:
- Cómo elegir presets y encuadres según YouTube (16:9) vs. Reels (9:16).
- Buenas prácticas de legibilidad: respeto de zonas seguras en Reels, duración ideal de subtítulos (máximo 2 líneas, ~35–42 caracteres en 16:9 y ~18–24 en 9:16).
- Flujo de **autoverificación visual**: tras añadir títulos o subtítulos, llamar a `render_preview_frame` en instantes clave e inspeccionar la imagen para confirmar que el texto no se sale del encuadre ni tapa elementos importantes antes del render final.

---

### C5. Interfaz Visual Ligera (Timeline + Reproductor)
Una UI minimalista para que el usuario pueda ver el video, reproducirlo, ajustar un corte o mover un texto a mano sin salir de su flujo local.

**Estrategia dual de visualización:**
- **Como MCP App en el Side Pane de Antigravity:** La herramienta `open_editor_ui` abre un panel interactivo (`aux_pane` / `global`) directamente dentro de Antigravity, adaptado automáticamente al tema claro/oscuro del host.
- **Como Web App local (`http://localhost:<puerto>`):** Accesible en el navegador a pantalla completa cuando se prefiera más espacio horizontal para la línea de tiempo.

**Módulos de la UI:**
1. **Reproductor con Overlay en vivo:** Reproduce los clips locales vía streaming HTTP (`Accept-Ranges: bytes` para scrubbing instantáneo), superponiendo en HTML/CSS/Canvas los textos, subtítulos y guías opcionales de *safe zones* de Instagram Reels sin tener que re-renderizar cada cambio.
2. **Línea de tiempo simplificada (4 carriles):**
   - Carril de Video (con miniaturas, bordes arrastrables para *trim*, iconos de transición entre clips y botón rápido de dividir en el cabezal).
   - Carril de Audio secundario.
   - Carril de Textos.
   - Carril de Subtítulos.
3. **Panel de propiedades contextual:** Al seleccionar un clip, transición, texto o subtítulo, muestra únicamente los controles básicos pertinentes.
4. **Sincronización en vivo:** Cuando Antigravity ejecuta una herramienta MCP (por ejemplo, añade subtítulos o corta un clip), la UI refleja el cambio automáticamente.

---

### C6. CLI Local (Opcional / Soporte)
Un punto de entrada ligero por terminal (`videdit`) útil para pruebas rápidas, automatizaciones o renderizado desatendido:
- `videdit inspect <archivo>`
- `videdit render <project.json> --out output.mp4 --quality standard`
- `videdit ui <project.json>` (abre el servidor local y la interfaz web)

---

## 5. Stack Tecnológico Recomendado

| Capa | Tecnología recomendada | Motivo |
| :--- | :--- | :--- |
| **Lenguaje principal (Core + MCP)** | **Python 3.11+** | Ligero, rápido de desarrollar, excelente soporte de MCP (`mcp` / `FastMCP`), ideal para orquestar FFmpeg y compatible con futuras extensiones locales (como `faster-whisper` para auto-subtítulos). |
| **Validación del esquema** | **Pydantic v2** | Validación estricta del `project.json` y generación automática de esquemas JSON claros para las herramientas MCP. |
| **Motor multimedia** | **FFmpeg + FFprobe** | Estándar de la industria, gratuito, local, rapidísimo y sin necesidad de implementar decodificación propia. |
| **Servidor local (UI + Media)** | **FastAPI + Uvicorn** | Sirve archivos locales con soporte de `Range` requests para video fluido, endpoints REST/WebSocket para la UI y baja huella de memoria. |
| **Interfaz visual (UI)** | **TypeScript + Preact/Vanilla + Vite (`vite-plugin-singlefile`)** | Bundle diminuto en un solo archivo HTML compatible con los requisitos de **MCP Apps** de Antigravity y con cualquier navegador moderno. |
| **Render de textos y subtítulos** | **Generador ASS propio + filtro `ass` de FFmpeg** | Tipografía nítida, estilos tipo Reels/YouTube consistentes y cero problemas de escapado de comandos en Windows. |

---

## 6. Estructura Propuesta del Repositorio

```text
VideoEditor/
├── DESIGN.md                     # Este documento de diseño
├── pyproject.toml                # Dependencias y punto de entrada Python
├── src/
│   └── videdit/
│       ├── __init__.py
│       ├── models/               # Esquemas Pydantic (Project, Clip, Text, Subtitle, Presets)
│       ├── core/                 # Operaciones del editor, cálculos de timeline, undo/redo, SRT
│       ├── media/                # Wrapper FFprobe, thumbnails, frames, generador ASS, compilador FFmpeg
│       ├── server/               # Servidor HTTP/WS local (streaming de media + API para UI)
│       ├── mcp_server/           # Servidor MCP (tools + recurso ui:// para MCP App)
│       └── cli.py                # Comandos CLI
├── ui/                           # Frontend ligero (Timeline + Reproductor + MCP App SDK)
│   ├── package.json
│   ├── index.html
│   └── src/
├── antigravity-plugin/           # Empaquetado listo para instalar en Antigravity
│   ├── plugin.json
│   ├── mcp_config.json
│   └── skills/
│       └── video-editor/
│           └── SKILL.md          # Guía de flujo y buenas prácticas para Antigravity
├── tests/                        # Pruebas unitarias (modelo, timeline, generador ASS y comandos FFmpeg)
└── projects/                     # Carpeta sugerida para proyectos locales (ignorada por git)
```

---

## 7. Flujos de Trabajo de Ejemplo

### Flujo A: Montaje completo asistido por Antigravity (Reel)
1. El usuario indica: *"Crea un Reel con estos 3 videos en `clips/`, quédate con los mejores momentos de 5 a 10 segundos de cada uno, añade un crossfade de 0.3s, un título inicial que diga 'Mi setup 2026' y estos subtítulos."*
2. Antigravity usa las herramientas MCP:
   - `create_project(preset="instagram_reels")`
   - `import_media(...)` para inspeccionar duración y resolución.
   - `add_clip(...)` + `set_clip_framing(fit_mode="cover")` + `set_transition(type="crossfade", duration=0.3)`.
   - `add_text(...)` respetando la zona segura superior y `set_subtitles(...)` con preset `reels_bold`.
3. Antigravity llama a `render_preview_frame` en 2 o 3 momentos clave y verifica visualmente que el texto y los subtítulos se ven bien.
4. Antigravity abre el panel visual con `open_editor_ui` para que el usuario revise el montaje, o ejecuta `render_video` directamente para generar el `.mp4`.

### Flujo B: Edición colaborativa (Agente + Usuario)
1. El usuario abre un proyecto existente en la UI ligera y recorta manualmente los clips en la línea de tiempo.
2. Luego pide a Antigravity: *"Añade transiciones suaves entre todos los clips, baja la música de fondo al 15% y coloca un título al inicio."*
3. Antigravity modifica el mismo `project.json` vía MCP; la UI se actualiza al instante y el usuario pulsa **Exportar**.

---

## 8. Hoja de Ruta por Fases

- **Fase 1 — Núcleo y Render Básico:** Esquema `project.json`, inspector `ffprobe`, importación de media, cortes/orden de clips, presets 16:9 / 9:16 y exportación MP4 por CLI.
- **Fase 2 — Transiciones, Textos y Subtítulos:** Soporte de `xfade`/`acrossfade`, pista de audio secundaria, generador `.ass`, importación/exportación `.srt`, presets visuales YouTube/Reels y extracción de frames de verificación.
- **Fase 3 — Integración con Google Antigravity:** Servidor MCP completo, configuración de plugin local y `SKILL.md` con reglas de edición y verificación visual.
- **Fase 4 — Interfaz Visual Ligera:** Servidor local HTTP con streaming `Range`, reproductor con overlay en vivo + safe zones, línea de tiempo simple de 4 carriles y empaquetado como MCP App para el Side Pane.
- **Fase 5 — Mejoras Opcionales (Post-MVP):** Transcripción automática local para subtítulos (`faster-whisper`), detección/corte automático de silencios y guardado de plantillas de estilo propias.
