# PLAN — Spec 013: Posición flexible de subtítulos (manual y vía agente MCP)

## 1. Modelo de proyecto (`src/videdit/models/project.py`)
- Ampliar `SubtitlesConfig` manteniendo 100% compatibilidad hacia atrás:
  - `position: TextPosition = TextPosition.BOTTOM_SAFE`
  - `x: float | None = Field(default=None, ge=0.0, le=1.0)`
  - `y: float | None = Field(default=None, ge=0.0, le=1.0)`
  - `@model_validator(mode="after")` `validate_subtitles_position`:
    - Si `position == TextPosition.CUSTOM`, exige ambos `x` e `y` en `[0.0, 1.0]`.
    - Si se pasan `x` e `y` con otro preset, promociona automáticamente `position = TextPosition.CUSTOM`.
    - Si se pasa solo uno de `x` o `y`, lanza `ValueError` claro en español.

## 2. Motor core, generador ASS, MCP, REST y CLI
- **`src/videdit/core/editor.py` (`set_subtitle_style`):**
  - Añadir parámetros opcionales `position: TextPosition | None = None`, `x: float | None = None`, `y: float | None = None`.
  - Reglas:
    - Si `x is not None` o `y is not None`: validar que vengan ambos en `[0.0, 1.0]` y fijar `position = TextPosition.CUSTOM`, `x = round(x, 4)`, `y = round(y, 4)`.
    - Si `position is not None` y `position != TextPosition.CUSTOM` (sin pasar `x`/`y`): fijar `position` y limpiar `x = None`, `y = None`.
    - Si `position == TextPosition.CUSTOM` sin pasar `x`/`y`: conservar `x`/`y` existentes si ya están definidos o lanzar `TimelineError` si faltan.
  - Exponer `subtitle_position` en `get_project_summary` (opcional informativo, compatible hacia atrás).
- **`src/videdit/media/ass_generator.py`:**
  - Extraer `_subtitle_position_layout(project: Project) -> tuple[int, int, int, int, str]` reutilizando `_safe_margins` y la misma geometría porcentual de zonas seguras que `text_track`:
    - `BOTTOM_SAFE`: `Alignment=2`, `MarginV` igual al comportamiento actual (`24%`/`23%` en Reels, `8%`/`6%` en 16:9).
    - `LOWER_THIRD`: `Alignment=2`, `MarginV = round(h * (0.28 if vertical else 0.18))`.
    - `CENTER`: `Alignment=5`, `MarginV = 0`.
    - `TOP_SAFE`: `Alignment=8`, `MarginV = round(h * (0.14 if vertical else 0.07))`.
    - `CUSTOM`: `Alignment=5`, `MarginV = 0`, `override_tag = f"{{\\pos({round(x * w)},{round(y * h)})}}"`.
  - Hacer que `_subtitle_style_line(project)` devuelva `(style_line, override_tag)` y anteponer `override_tag` al texto de cada `Dialogue: 0,...,Subtitle,...` cuando exista.
- **`src/videdit/server/app.py` (`SubtitleStylePayload` y `PATCH /api/subtitles/style`):**
  - Añadir `position: TextPosition | None = None`, `x: float | None = None`, `y: float | None = None` y pasarlos a `set_subtitle_style`.
- **`src/videdit/mcp_server/server.py` (`set_subtitle_style`) y `antigravity-plugin/skills/video-editor/SKILL.md`:**
  - Añadir parámetros opcionales `position: str | None = None`, `x: float | None = None`, `y: float | None = None` a la herramienta MCP `set_subtitle_style` (validando `TextPosition` con `_parse_enum`), devolver posición actual en la respuesta y documentarlo en `SKILL.md`.
- **`src/videdit/cli.py` (`subtitle style`):**
  - Añadir flags opcionales `--position`, `--x`, `--y` en el subcomando `subtitle style`.

## 3. Lógica pura y UI manual (`ui/src/subtitle_position.ts`, `ui/src/main.ts`, `ui/src/styles.css`, `ui/src/types.ts`)
- **`ui/src/types.ts`:**
  - Añadir `position?: TextPosition`, `x?: number | null`, `y?: number | null` a `SubtitlesConfig`.
- **`ui/src/subtitle_position.ts` + `ui/src/subtitle_position.test.ts` (puro, testeable en Node):**
  - `computeSubtitleCssPosition(subtitles, isVertical)`: devuelve el estilo CSS exacto (`left`, `right`, `top`, `bottom`, `transform`) coincidente con `ass_generator.py` para `bottom_safe`, `lower_third`, `center`, `top_safe` y `custom (x, y)`.
  - `computeDraggedSubtitleCoords(clientX, clientY, stageRect)`: convierte las coordenadas del puntero sobre `.stage` en `{ x, y }` normalizados y acotados a `[0.05, 0.95]` redondeados a `0.005`.
  - `defaultCustomCoords(position, isVertical)`: al cambiar el selector a `Personalizada` desde un preset, inicializa `x`/`y` en la posición visual equivalente del preset previo para evitar saltos bruscos.
- **`ui/src/styles.css`:**
  - Permitir interacción con el puntero sobre `.subtitle-overlay` (`pointer-events: auto; cursor: grab; user-select: none; touch-action: none;`), efecto visual sutil al pasar el cursor (`outline: 1px dashed rgba(251, 191, 36, 0.7)`) y clase `.dragging` (`cursor: grabbing`) mientras se arrastra sobre el reproductor.
- **`ui/src/main.ts`:**
  - En `renderOverlaysOnly()`: usar `computeSubtitleCssPosition(proj.subtitles, isVertical)` y adjuntar el evento `pointerdown` en `.subtitle-overlay` para arrastrar el subtítulo libremente sobre `.stage` (mostrando badge flotante `X: 50% · Y: 72%` y haciendo `bridge.setSubtitleStyle({ position: "custom", x, y })` una sola vez en `pointerup`).
  - En `renderInspector()` (tanto en la pestaña `Subs` como en `Props` sin selección):
    - Añadir selector **Posición** (`Inferior segura`, `Tercio inferior`, `Centro`, `Superior segura`, `Personalizada`).
    - Mostrar sliders + lectura porcentual **X (%)** (`5%–95%`) e **Y (%)** (`5%–95%`) cuando el modo es `Personalizada`, con actualización en vivo en la vista previa y guardado al pulsar `Actualizar estilo` (o al soltar el slider).
- **`ui/src/bridge.ts`:** actualizar versión de `App` a `0.13.281226`.

## 4. Versionado, compilación y pruebas
- Actualizar versión a `0.13.281226` en `pyproject.toml`, `src/videdit/__init__.py`, `ui/package.json` y `ui/src/bridge.ts`.
- Crear `tests/test_phase13_subtitle_position.py` cubriendo:
  - Compatibilidad hacia atrás al cargar `project.json` sin `position`/`x`/`y`.
  - Validación de `SubtitlesConfig` y `set_subtitle_style` (presets, `custom`, limpieza de `x`/`y`, errores con solo `x`).
  - Generación ASS para los 5 modos (`bottom_safe`, `lower_third`, `center`, `top_safe`, `custom` con `{\pos(px,py)}`).
  - Integración REST (`PATCH /api/subtitles/style`), MCP (`set_subtitle_style`) y render real de fotograma de comprobación (`render_preview_frame`) en 9:16 con subtítulo en `top_safe` y `custom`.
- Ejecutar `npm --prefix ui run build`, `node --test --experimental-strip-types ui/src/*.test.ts` y `uv run --no-sync pytest`.
- Documentar validación en `specs/013_subtitle_position/VALIDATION.md`, `DEV_LOG.md` y `MEMORY.md`.
