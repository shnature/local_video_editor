# Spec 003 — Fase 3: Integración Nativa con Google Antigravity (Servidor MCP, Undo/Redo y Plugin)

## Contexto y objetivo
Conectar el motor local de edición (Fases 1 y 2, `v0.2.261226`) directamente con **Google Antigravity** mediante un **Servidor MCP** estándar (transporte `stdio`), un historial reversible `undo`/`redo` en sesión y un **Plugin empaquetado** (`plugin.json`, `mcp_config.json`, `SKILL.md` y logo SVG). Con esto, Antigravity podrá crear proyectos, importar y analizar media, cortar/reordenar clips, aplicar transiciones, añadir música, títulos y subtítulos, inspeccionar fotogramas generados con `render_preview_frame` y renderizar el MP4 final de forma determinista y no destructiva. Esta spec corresponde a la versión `0.3.<DDMMAA>` en la rama `spec/003-fase3-integracion-antigravity-mcp`.

## Usuarios / actores
- **Google Antigravity (agente IA):** opera todas las herramientas MCP de edición, consulta el estado del proyecto, verifica visualmente fotogramas antes de exportar y sigue las buenas prácticas definidas en la Skill `video-editor`.
- **Usuario personal (creador):** pide montajes o ajustes en lenguaje natural a Antigravity e instala/activa el plugin local `local-video-editor` en su entorno de Antigravity.

## Historias de usuario
- **H1:** Como usuario, quiero pedirle a Google Antigravity en lenguaje natural que monte un video de YouTube o un Reel a partir de mis clips locales para que ejecute todo el flujo (importar, recortar, transiciones, textos, subtítulos y render) mediante herramientas estructuradas y fiables.
- **H2:** Como usuario, quiero poder decir "deshaz el último cambio" o "reházlo" para revertir o recuperar ediciones hechas durante la sesión sin perder el proyecto.
- **H3:** Como agente (Antigravity), quiero herramientas MCP claras con respuestas estructuradas (incluyendo el resumen actualizado y avisos de limpieza de transiciones) y una Skill (`SKILL.md`) que me guíe en zonas seguras, legibilidad y verificación visual mediante `render_preview_frame`.
- **H4:** Como usuario, quiero instalar o actualizar el plugin `local-video-editor` en Antigravity de forma sencilla sin editar archivos de configuración a mano.

## Requisitos funcionales (criterios de aceptación en EARS)

### 1. Historial `undo` / `redo` y gestión de sesión de proyecto
- **RF-1:** MIENTRAS exista un proyecto abierto en la sesión del servidor MCP, EL SISTEMA mantendrá una pila de historial en memoria (`undo_stack` y `redo_stack`, con límite configurable de 50 snapshots JSON por defecto) registrando el estado previo antes de cada operación mutadora.
- **RF-2:** CUANDO se invoque `undo`, EL SISTEMA restaurará el estado anterior del proyecto, moverá el estado actual a `redo_stack`, guardará `project.json` de forma atómica y devolverá el resumen actualizado.
- **RF-3:** CUANDO se invoque `redo`, EL SISTEMA restaurará el estado siguiente desde `redo_stack`, actualizará `undo_stack`, guardará `project.json` de forma atómica y devolverá el resumen actualizado.
- **RF-4:** SI se invoca `undo` o `redo` con la pila vacía, ENTONCES EL SISTEMA devolverá un error informativo en español sin alterar el proyecto.
- **RF-5:** CUANDO se ejecute una nueva mutación tras uno o varios `undo`, EL SISTEMA limpiará `redo_stack`.

### 2. Servidor MCP (`videdit-mcp`)
- **RF-6:** EL SISTEMA expondrá un servidor MCP en Python (`FastMCP`, transporte `stdio`) ejecutable mediante el comando `videdit-mcp` (y `videdit mcp`).
- **RF-7:** EL SISTEMA permitirá trabajar con un proyecto activo en sesión (`create_project` / `open_project`) y, adicionalmente, aceptará un parámetro opcional `project_path` en las herramientas para operar sobre un proyecto explícito sin perder contexto.
- **RF-8:** EL SISTEMA expondrá herramientas MCP completas y tipadas sobre el núcleo existente:
  - **Proyecto e historial:** `create_project`, `open_project`, `get_project_summary`, `set_project_preset`, `undo`, `redo`, `list_fonts`.
  - **Media:** `inspect_media`, `import_media`, `list_media`.
  - **Clips (`video_track`):** `add_clip`, `trim_clip`, `split_clip`, `move_clip`, `update_clip`, `remove_clip`.
  - **Transiciones:** `set_transition`, `remove_transition`.
  - **Audio auxiliar (`audio_track`):** `add_audio_clip`, `update_audio_clip`, `remove_audio_clip`, `list_audio_clips`.
  - **Textos (`text_track`):** `add_text`, `update_text`, `remove_text`, `list_texts`.
  - **Subtítulos:** `import_srt`, `export_srt`, `set_subtitles`, `add_subtitle`, `update_subtitle`, `remove_subtitle`, `set_subtitle_style`, `list_subtitles`.
  - **Inspección y Render:** `render_preview_frame`, `render_video`, `get_render_status`.
- **RF-9:** CUANDO una herramienta mutadora finalice con éxito, EL SISTEMA guardará `project.json` atómicamente y devolverá una respuesta JSON estructurada con `ok: true`, el recurso creado/modificado, `warnings` (si se limpiaron transiciones automáticamente), `can_undo`/`can_redo` y un resumen conciso del timeline.
- **RF-10:** SI una herramienta falla por validación, archivo inexistente o ausencia de proyecto activo, ENTONCES EL SISTEMA capturará el error sin cerrar el servidor MCP y devolverá un mensaje claro en español (`ok: false`, `error: ...`).
- **RF-11:** CUANDO se invoque `render_video` con `background=False` (por defecto), EL SISTEMA ejecutará el render y devolverá el resultado completo; CUANDO se invoque con `background=True`, EL SISTEMA lanzará el render en un hilo en segundo plano devolviendo un `job_id` consultable con `get_render_status(job_id)` (`running`, `completed`, `failed`).
- **RF-12:** CUANDO se invoque `render_preview_frame`, EL SISTEMA extraerá el fotograma PNG/JPG en el instante solicitado y devolverá la ruta absoluta del archivo generado junto con sus dimensiones para que Antigravity pueda inspeccionarlo visualmente con `read_file`.

### 3. Empaquetado como Plugin de Google Antigravity (`antigravity-plugin/`)
- **RF-13:** EL SISTEMA incluirá el paquete del plugin en `antigravity-plugin/` con:
  - `plugin.json` (`name: "local-video-editor"`, descripción en español, `logo: "assets/logo.svg"`, `suggestedPrompts` de ejemplo).
  - `mcp_config.json` configurado para lanzar el servidor MCP local `videdit-mcp` vía `uv`.
  - `assets/logo.svg` (icono vectorial ligero propio).
  - `skills/video-editor/SKILL.md` con instrucciones claras para Antigravity: flujo de montaje YouTube (16:9) vs. Reels (9:16), respeto a zonas seguras, pautas de legibilidad de subtítulos (~18–24 caracteres/línea en 9:16, ~35–42 en 16:9, máx. 2 líneas), fuentes disponibles (`Segoe UI` por defecto), uso de `undo`/`redo`, edición no destructiva y ciclo obligatorio de verificación visual (`render_preview_frame` + `read_file`) antes de `render_video`.
- **RF-14:** EL SISTEMA proveerá un subcomando CLI `videdit install-plugin [--target <dir>]` que copie el bundle `antigravity-plugin/` al directorio de plugins de Antigravity (`%USERPROFILE%\.gemini\config\plugins\local-video-editor` por defecto) rellenando en `mcp_config.json` la ruta absoluta real del repositorio local para que el servidor MCP arranque desde cualquier workspace.

## Requisitos no funcionales
- **Protocolo limpio (`stdio`):** El servidor MCP nunca debe imprimir texto suelto por `stdout` (solo JSON-RPC del protocolo MCP); cualquier log interno debe ir a `stderr`.
- **Ligereza:** Añadir únicamente la dependencia oficial `mcp` (`FastMCP`), sin servidores web pesados aún (la UI/FastAPI pertenece a la Fase 4).
- **Edición no destructiva:** Ninguna herramienta MCP podrá modificar ni eliminar archivos de media originales.
- **Compatibilidad Windows:** Rutas resueltas con `pathlib.Path`, `mcp_config.json` compatible con Windows (`uv` + ruta del proyecto sin depender de `bash`).
- **Versionado:** Actualizar `pyproject.toml` y `src/videdit/__init__.py` a `0.3.<DDMMAA>`.

## Casos límite
- Llamar a herramientas de edición sin haber llamado antes a `create_project` ni `open_project` y sin pasar `project_path` → error claro en español indicando cómo abrir/crear un proyecto.
- Abrir un segundo proyecto distinto con `open_project` → reinicia las pilas `undo`/`redo` del proyecto anterior para no mezclar historiales.
- Cambiar de proyecto pasando `project_path` explícito diferente al activo → carga ese proyecto y actualiza la sesión limpiamente.
- Exceder el límite de historial (p. ej. > 50 mutaciones) → descarta los snapshots más antiguos manteniendo las 50 operaciones más recientes.
- `get_render_status` con un `job_id` inexistente → error claro en español.
- `render_video(background=True)` que falla en FFmpeg → el estado del job pasa a `failed` conservando el detalle del error en `error`.
- `videdit install-plugin` ejecutado sobre una instalación previa → actualiza los archivos del plugin de forma idempotente sin corromper otros plugins en `~/.gemini/config/plugins/`.

## Fuera de alcance
- Interfaz visual web, servidor HTTP/WS de streaming y recurso `ui://` de MCP App para el Side Pane (Fase 4).
- Transcripción automática de audio a subtítulos (`faster-whisper`) o detección de silencios (Fase 5).
- Edición directa de `~/.gemini/config/config.json` (la activación del plugin la realiza el usuario desde la página de Plugins en Antigravity).

## Criterios de finalización
1. Todas las pruebas existentes (Fases 1 y 2) y las nuevas pruebas de Fase 3 (historial `undo`/`redo`, llamadas a herramientas MCP, handshake/listado real del servidor MCP vía protocolo, render en segundo plano, `install-plugin` y validación de `plugin.json`/`mcp_config.json`/`SKILL.md`) pasan en verde con `uv run pytest -v` y 0 warnings.
2. Verificación end-to-end del servidor MCP ejecutando un flujo real completo (crear proyecto → importar media → añadir/editar clips y transición → `undo` → `redo` → añadir texto y subtítulos → `render_preview_frame` → `render_video` y comprobar `.mp4` con `ffprobe`).
3. Validación del bundle en `antigravity-plugin/` (JSON válido, `SKILL.md` completo, `logo.svg` válido) y prueba de `videdit install-plugin`.
4. Registro de validación en `specs/003_fase3_integracion_antigravity_mcp/VALIDATION.md`, actualización de `MEMORY.md`, `DEV_LOG.md`, versión `0.3.<DDMMAA>` y aprobación del usuario para commits y merge a `main`.

## Dudas abiertas
*(Todas resueltas el 2026-12-26)*
- **Dependencia oficial `mcp`:** Resuelto — aprobada la incorporación de `mcp>=1.2` en `pyproject.toml`.
- **Instalación local del plugin en Antigravity:** Resuelto — además de mantener `antigravity-plugin/` en el repositorio, al validar la Fase 3 se ejecutará `videdit install-plugin` para instalarlo en `~/.gemini/config/plugins/local-video-editor/`.
