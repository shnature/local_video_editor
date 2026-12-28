# Spec 012 — Contraste oscuro en menús desplegables e inicio autónomo de proyectos desde la UI

## Contexto y objetivo
Actualmente existen dos fricciones importantes en el uso diario de la aplicación:
1. **Contraste ilegible en menús desplegables (`<select>` / `<option>`):** en Windows/Chromium y en el Side Pane de Antigravity, los menús desplegables nativos muestran fondo blanco mientras el texto heredado es blanco, volviendo invisibles las opciones no seleccionadas.
2. **Dependencia del agente para iniciar:** al abrir el editor en el Side Pane de Antigravity (o en navegador sin proyecto cargado), la pantalla vacía únicamente indica pedirle al agente que ejecute `create_project` o `open_project`, sin ofrecer botones para crear o abrir un proyecto directamente con un clic, ni una opción en la barra superior para cambiar de proyecto más adelante.

Esta spec resuelve ambos problemas asegurando un contraste oscuro limpio y consistente en todos los desplegables y permitiendo inicializar, crear o abrir proyectos de forma 100% autónoma desde la interfaz visual.

## Usuarios / actores
- **Usuario creador de contenido** que abre el editor directamente desde el Side Pane de Antigravity o el navegador local sin tener que escribir instrucciones al agente para comenzar a editar.

## Historias de usuario
- **H1:** Como usuario quiero que todos los menús desplegables de la aplicación tengan fondo oscuro acorde al tema y texto blanco legible en todas sus opciones (seleccionadas y no seleccionadas).
- **H2:** Como usuario quiero que al abrir la app sin proyecto activo aparezca una pantalla de inicio con un botón de un clic para crear un proyecto nuevo (con nombre, formato YouTube/Reels y carpeta por defecto editable) y un botón para abrir un `project.json` existente mediante el selector nativo.
- **H3:** Como usuario quiero disponer de un botón «Proyecto» en la barra superior cuando ya tengo un proyecto abierto para crear o abrir otro proyecto en cualquier momento sin reiniciar la app ni pedírselo al agente.

## Requisitos funcionales (criterios de aceptación en EARS)
- **RF-1 (Contraste oscuro en desplegables):** EL SISTEMA aplicará `color-scheme: dark` en el documento y en los controles `<select>`, junto con estilos explícitos en `select`, `select option` y `select optgroup` con fondo oscuro (`#1f2430` / `#161922`), texto blanco de alto contraste (`#f1f5f9`) y resaltado visible para la opción seleccionada/activa, ignorando anulaciones de tema claro del host en los desplegables.
- **RF-2 (Pantalla de inicio autónoma sin proyecto activo):** MIENTRAS `has_project` sea `false`, EL SISTEMA mostrará una tarjeta de bienvenida funcional (tanto en el Side Pane de Antigravity como en navegador local) con:
  - **Crear nuevo proyecto:** nombre sugerido (editable, p. ej. `mi_video`), selector de formato (`YouTube 16:9 (1080p)` / `Instagram Reels 9:16`), selector de FPS (`30 fps` / `60 fps`), ruta de guardado pre-rellenada por defecto en `~/videdit_projects/<nombre>/project.json` (editable y con botón opcional `📁 Elegir ubicación…`) y botón primario **Crear proyecto**.
  - **Abrir proyecto existente:** campo de ruta `.json` + botón `📁 Examinar (.json)…` (selector nativo del sistema) y botón **Abrir proyecto**.
- **RF-3 (Creación y apertura vía REST y MCP App):** CUANDO el usuario pulse «Crear proyecto» o «Abrir proyecto» desde la UI, EL SISTEMA creará o abrirá el `project.json` en la sesión activa (vía herramientas MCP `create_project` / `open_project` en Side Pane o vía endpoints REST `POST /api/project/create` y `POST /api/project/open` en navegador local), actualizará el estado de la interfaz al editor completo inmediatamente y notificará por WebSocket `/ws`.
- **RF-4 (Selector nativo para proyectos `.json`):** CUANDO el usuario pulse `📁 Examinar (.json)…` o `📁 Elegir ubicación…`, EL SISTEMA abrirá el diálogo nativo del sistema filtrado a archivos `*.json` (`kind = "project"` para abrir o `kind = "project_save"` para guardar nuevo `.json`), sin bloquear el servidor y manejando cancelación limpiamente.
- **RF-5 (Botón «Proyecto» en la barra superior):** MIENTRAS haya un proyecto abierto, EL SISTEMA mostrará un botón `Proyecto` en la barra superior que abre un modal para crear un proyecto nuevo o abrir otro proyecto existente en cualquier momento (limpiando selección, pausando reproducción y cargando el nuevo proyecto).
- **RF-6 (Ruta por defecto proporcionada por backend):** EL SISTEMA incluirá en `EditorStatePayload` una ruta base sugerida (`default_projects_dir`, p. ej. `<home>/videdit_projects`) para que la UI construya rutas válidas en Windows/Linux/macOS sin rutas hardcodeadas.
- **RF-7 (Manejo de errores):** SI se intenta abrir un `.json` inexistente o corrupto, o crear un proyecto con nombre/ruta vacíos o inválidos, ENTONCES EL SISTEMA devolverá un error claro en español (toast + HTTP 400 / `ok: false`) manteniendo intacto el estado anterior.

## Requisitos no funcionales
- **Compatibilidad:** Funciona tanto en el Side Pane de Antigravity (MCP App, incluso antes de que el agente haya creado ningún proyecto) como en navegador local (`videdit ui`).
- **Consistencia visual:** Todos los `<select>` (topbar, inspector, modales de importación, exportación y proyecto) muestran fondo oscuro y texto blanco con contraste ≥ 7:1.
- **Edición no destructiva:** Abrir o cambiar de proyecto no modifica ni borra archivos de media ni proyectos previos.
- **Idioma:** Toda la interfaz, filtros de diálogo y mensajes en español.

## Casos límite
- Abrir la app en Side Pane cuando el host de Antigravity tiene tema claro: los desplegables siguen forzando fondo oscuro y texto blanco para garantizar legibilidad total.
- Crear proyecto en una subcarpeta que aún no existe (ej. `~/videdit_projects/mi_reel/project.json`): el backend crea automáticamente las carpetas padres (`mkdir(parents=True, exist_ok=True)`).
- Cancelar el diálogo nativo de selección/guardado de `.json`: no muestra error y conserva el valor previo del campo.
- Cambiar de proyecto mientras el video está en reproducción: se pausa el reproductor, se limpia `AudioTrackPool`, se reinicia `playhead = 0` y `selection = { kind: "none" }`.
- Nombre de proyecto con espacios o caracteres especiales al generar la ruta automática: se sanea el nombre de carpeta manteniendo el nombre legible del proyecto.

## Fuera de alcance
- Lista persistente de «proyectos recientes» en base de datos externa.
- Plantillas de proyecto con clips precargados.
- Modo claro completo de toda la aplicación (la aplicación mantiene identidad oscura consistente).

## Criterios de finalización
- Estilos oscuros de `color-scheme: dark`, `select`, `option` y `optgroup` aplicados en `ui/src/styles.css` y preservados aunque el host cambie de tema.
- Endpoints `POST /api/project/create`, `POST /api/project/open` y soporte `project` / `project_save` en `file_picker.py` probados con `pytest`.
- Lógica pura de construcción/saneamiento de ruta por defecto para nuevos proyectos probada con `node --test`.
- Build limpio de la UI (`npm --prefix ui run build`) y toda la suite Python (`uv run --no-sync pytest`) + Node en verde.
- Versión actualizada a `0.12.281226` en `pyproject.toml`, `src/videdit/__init__.py`, `ui/package.json` y `ui/src/bridge.ts`.
- Documentación de validación en `specs/012_dark_dropdowns_and_ui_startup/VALIDATION.md`, `DEV_LOG.md` y `MEMORY.md`.

## Dudas abiertas
- Ninguna (alcance y opciones confirmados con el usuario).
