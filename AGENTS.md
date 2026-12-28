# AGENTS.md — Editor de Video Local (Antigravity)

Editor de video sencillo, ligero y 100% local para uso personal, diseñado para producir videos simples de YouTube (16:9) e Instagram Reels (9:16) y ser operado directamente por Google Antigravity (vía MCP) junto con una interfaz visual ligera.

## Stack y estructura
- **Backend / Motor / MCP:** Python 3.11+ (`pydantic` v2 para el modelo, `mcp`/`FastMCP` para herramientas de Antigravity, `fastapi` + `uvicorn` para servidor local de medios/UI).
- **Motor multimedia:** `ffmpeg` y `ffprobe` locales como única dependencia binaria externa.
- **Textos y subtítulos:** Generación de archivo temporal `.ass` (Advanced SubStation Alpha) aplicado con el filtro `ass` de FFmpeg.
- **Interfaz visual:** Frontend ligero (TypeScript + Vite `vite-plugin-singlefile`) embebible como MCP App en el Side Pane de Antigravity y usable en navegador local (`localhost`).
- **Estructura principal:**
  - `DESIGN.md` — Arquitectura y hoja de ruta por fases.
  - `MEMORY.md` — Memoria resumida entre sesiones (máx. ~50 líneas).
  - `DEV_LOG.md` — Registro cronológico y detallado de cambios de código.
  - `SpecDrivenDev_/spec_plantilla.md` — Plantilla base para redactar especificaciones.
  - `specs/<Nombre_spec>/` — Documentos por fase/funcionalidad (`spec.md`, `PLAN.md` y registros de validación).
  - `src/videdit/` — Código fuente (`models/`, `core/`, `media/`, `server/`, `mcp_server/`, `cli.py`).
  - `ui/` — Interfaz web ligera (Timeline + Reproductor).
  - `antigravity-plugin/` — Manifiesto (`plugin.json`, `mcp_config.json`) y `skills/video-editor/SKILL.md`.
  - `tests/` — Pruebas unitarias.

## Convenciones
- Textos de la interfaz, documentación, mensajes al usuario y registros en **español**.
- Identificadores de código (clases, funciones, variables, claves JSON y nombres de herramientas MCP) en **inglés**, claros y descriptivos.
- Código simple, modular y fácil de mantener; comentarios breves solo cuando expliquen el *porqué* de algo no obvio.
- Mantener el alcance del MVP: priorizar simplicidad y ligereza frente a funciones complejas.

## Datos (`project.json`)
- `project.json` es la **única fuente de verdad** del proyecto (versión, presets, inventario de `media`, `video_track`, `audio_track`, `text_track` y `subtitles`).
- **Edición estrictamente no destructiva:** nunca modificar, renombrar ni borrar los archivos originales de media del usuario.
- Si cambias la estructura de `project.json`, mantén compatibilidad hacia atrás (valores por defecto o migración) para no romper proyectos existentes.

## Puntos críticos (fácil equivocarse)
- **Rutas en Windows con FFmpeg:** usa `pathlib.Path` y escapa correctamente las rutas pasadas a filtros como `ass=...` (en Windows los dos puntos `C:` y las barras `\` rompen el parser de filtros de FFmpeg si no se escapan o se usa ruta relativa/temporal).
- **Transiciones y duración del timeline:** las transiciones `xfade` / `acrossfade` solapan dos clips y **acortan** la duración total del video. El cálculo de timestamps de la línea de tiempo (y la sincronización de textos/subtítulos) debe tener en cuenta ese solapamiento.
- **Normalización antes de `concat` / `xfade`:** los clips de entrada pueden tener distinta resolución, `fps`, `sar`/`dar`, rotación móvil o formato de píxel. Normaliza siempre a la resolución del proyecto, `fps` constante, `setsar=1` y `yuv420p` antes de concatenar o aplicar transiciones.
- **Zonas seguras en Reels (9:16):** evita colocar textos o subtítulos en los márgenes donde Instagram superpone botones y descripción (zona inferior y borde derecho).

## Flujo de desarrollo (Spec-Driven Development)
**Todo desarrollo del proyecto** (nuevas funcionalidades, mejoras y correcciones de errores, no solo las fases iniciales de `DESIGN.md`) se realiza siguiendo un ciclo SDD sencillo y ordenado **paso a paso, nunca avanzando automáticamente entre fases**, guardando toda la documentación en `specs/<Nombre_spec>/`:
1. **Especificación (`spec.md`):** antes de redactar o cerrar `spec.md`, hacer preguntas aclaratorias al usuario sobre alcance, comportamiento esperado y casos límite; luego redactar `specs/<Nombre_spec>/spec.md` usando la plantilla `SpecDrivenDev_/spec_plantilla.md` (contexto, historias de usuario, requisitos en formato EARS, casos límite, fuera de alcance, criterios de finalización y dudas abiertas). **Detenerse y pedir aprobación explícita del usuario antes de pasar al paso 2.**
2. **Planificación (`PLAN.md`):** redactar `specs/<Nombre_spec>/PLAN.md` detallando los archivos, componentes, pasos técnicos y pruebas necesarias para cumplir con `spec.md`. **Detenerse y pedir aprobación explícita del usuario antes de pasar al paso 3.**
3. **Implementación:** implementar el código siguiendo `PLAN.md` de forma enfocada y sin introducir alcance extra. **Al terminar, pedir aprobación explícita del usuario antes de cerrar/validar o comitear si corresponde.**
4. **Validación:** comprobar todos los criterios de finalización de `spec.md` (pruebas unitarias, verificación multimedia/visual) y dejar registro de los resultados en la carpeta de la spec y en `DEV_LOG.md`. **Esperar aprobación explícita del usuario antes de comitear, pushear o mergear a `main`.**

## Git, ramas y versionado
- **Una rama por spec:** el desarrollo de cada nueva spec (feature, mejora o fix) se realiza en su propia rama (p. ej. `spec/006-fix-...`). Solo cuando la spec esté completamente validada se hace merge a `main`.
- **Commits y push con aprobación previa:** cada cambio se comitea en la rama correspondiente **únicamente tras la aprobación explícita del usuario**, y tras cada commit aprobado se ejecuta `git push` a `origin` para mantener la rama sincronizada en GitHub.
- **Versionado (`0.<n>.<DDMMAA>`):**
  - La Fase 1 (Spec 001) corresponde a la versión `0.1.261226`.
  - Cada nueva spec desarrollada incrementa `<n>` con el formato `0.<n>.<DDMMAA>` (día, mes y año en 2 dígitos), actualizando `pyproject.toml` y `src/videdit/__init__.py`.

## Forma de trabajar
- Haz solo lo que se pide: no añadas funcionalidades fuera de alcance por tu cuenta.
- Cambios pequeños, enfocados y verificables; no reescribas lo que ya funciona.
- Al terminar una tarea, resume brevemente qué cambiaste y cualquier decisión que el usuario deba revisar.

## Memoria y registro de cambios
### `MEMORY.md` (estado entre sesiones)
- **Al empezar una sesión:** lee `MEMORY.md` para conocer el estado actual del proyecto, las decisiones tomadas y los errores a evitar.
- **Al terminar cada tarea:** actualiza `MEMORY.md` reflejando el estado actual, decisiones importantes (con su porqué) y aprendizajes nuevos.
- **Mantenlo breve (máximo ~50 líneas):** resume o elimina lo que ya no aporte valor.
- Si un aprendizaje se convierte en una regla permanente del proyecto, propón moverlo a `AGENTS.md` en lugar de dejarlo en `MEMORY.md`.
- **Nunca guardes datos sensibles** (claves, tokens, contraseñas ni datos personales).

### `DEV_LOG.md` (registro técnico detallado)
- **Al terminar cada tarea o modificación de código:** añade una entrada en `DEV_LOG.md` detallando:
  - Fecha y fase/tarea.
  - Archivos creados, modificados o eliminados.
  - Resumen técnico de cambios (clases, funciones, esquemas, comandos o dependencias).
  - Pruebas ejecutadas y resultado de verificación.

## Límites
- ✅ **Siempre:**
  - Leer `MEMORY.md` al iniciar una sesión.
  - Seguir el flujo SDD paso a paso (`spec.md` → aprobación → `PLAN.md` → aprobación → Implementación → Validación) en `specs/<Nombre_spec>/` para todo desarrollo (funcionalidades, mejoras y correcciones de errores), haciendo preguntas al elaborar la spec y pidiendo aprobación explícita antes de cada siguiente fase.
  - Desarrollar cada nueva spec en su propia rama y mergear a `main` solo tras validar.
  - Pedir aprobación previa al usuario antes de hacer `git commit` (y hacer `git push` de la rama tras cada commit aprobado; pedir también aprobación antes de mergear a `main`).
  - Mantener el versionado `0.<n>.<DDMMAA>` por cada spec.
  - Actualizar `MEMORY.md` al terminar cada tarea.
  - Actualizar `DEV_LOG.md` al terminar cada tarea y modificación, con detalle de los cambios realizados.
  - Respetar la edición no destructiva (nunca alterar archivos de media originales).
  - Mantener textos de interfaz y documentación en español.
- ⚠️ **Pregunta antes:**
  - Añadir nuevas dependencias externas o librerías pesadas.
  - Cambiar el esquema de `project.json` de forma incompatible.
  - Introducir funcionalidades fuera del MVP definido en `DESIGN.md`.
- 🚫 **Nunca:**
  - Introducir frameworks pesados de escritorio (como Electron) o servicios en la nube obligatorios.
  - Modificar o eliminar archivos de media originales del usuario.
  - Guardar credenciales, tokens o datos personales en `MEMORY.md`, `DEV_LOG.md` o en el repositorio.

## Verificación
- **Pruebas unitarias:** ejecutar `pytest` tras cada cambio en el modelo, cálculos de timeline, generador `.ass` o compilador de comandos FFmpeg.
- **Verificación multimedia:** comprobar con `ffmpeg`/`ffprobe` que los renders de prueba se generan sin errores, con resolución/fps esperados y audio sincronizado.
- **Verificación visual:** cuando se toquen textos, subtítulos o encuadres (16:9 / 9:16), extraer fotogramas de prueba (`render_preview_frame`) para confirmar que no hay recortes ni solapamientos.
