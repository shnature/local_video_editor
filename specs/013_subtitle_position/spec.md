# Spec 013 — Posición flexible de subtítulos (manual y vía agente MCP)

## Contexto y objetivo
Actualmente todos los subtítulos del proyecto se renderizan y previsualizan en una posición fija inferior (`bottom_safe`), sin posibilidad de moverlos al tercio inferior, centro, parte superior o a coordenadas libres. Esto limita composiciones donde la zona inferior está ocupada por gráficos, caras o interfaz móvil.

Esta spec permite configurar de forma global la posición de los subtítulos (presets en zonas seguras y coordenadas personalizadas `x`/`y` en `[0.0, 1.0]`), tanto de manera manual en la interfaz (controles en inspector y arrastre directo sobre la vista previa del video) como desde el agente Antigravity (herramienta MCP `set_subtitle_style`) y la CLI, manteniendo total compatibilidad hacia atrás con proyectos `project.json` existentes y fidelidad 1:1 entre la vista previa y el renderizado ASS/FFmpeg.

## Usuarios / actores
- **Usuario creador de contenido** que ajusta visualmente la ubicación de los subtítulos en el editor (eligiendo un preset o arrastrándolos directamente sobre el reproductor).
- **Agente Antigravity** (y usuarios de CLI) que posiciona subtítulos mediante `set_subtitle_style` (p. ej. «sube los subtítulos al centro» o «coloca los subtítulos en `y=0.72`»).

## Historias de usuario
- **H1:** Como creador quiero elegir un preset de posición global para los subtítulos (`Inferior segura`, `Tercio inferior`, `Centro`, `Superior segura`) o coordenadas personalizadas (`X%`, `Y%`) desde el inspector.
- **H2:** Como creador quiero arrastrar directamente el bloque de subtítulo sobre la vista previa del video para ubicarlo visualmente con precisión (respetando visualmente las guías de zonas seguras) y que esa posición se guarde automáticamente en el proyecto.
- **H3:** Como usuario de Antigravity quiero pedirle al agente que cambie la posición de los subtítulos (`position`, `x`, `y`) y que el cambio se refleje de inmediato en la vista previa y en el video MP4 exportado.

## Requisitos funcionales (criterios de aceptación en EARS)
- **RF-1 (Modelo de proyecto compatible hacia atrás):** EL SISTEMA ampliará `SubtitlesConfig` en `project.json` con los campos opcionales `position: TextPosition = TextPosition.BOTTOM_SAFE`, `x: float | None = None` (`0.0 <= x <= 1.0`) e `y: float | None = None` (`0.0 <= y <= 1.0`). SI un `project.json` antiguo no contiene esos campos, ENTONCES EL SISTEMA cargará por defecto `position = "bottom_safe"`, `x = None`, `y = None` sin errores.
- **RF-2 (Validación de coordenadas personalizadas):** SI `position == "custom"`, ENTONCES EL SISTEMA exigirá ambos valores `x` e `y` dentro de `[0.0, 1.0]`. SI se proporcionan `x` e `y` sin indicar `position="custom"`, ENTONCES EL SISTEMA promocionará automáticamente `position` a `"custom"`. SI se cambia a un preset no personalizado (`bottom_safe`, `lower_third`, `center`, `top_safe`) sin pasar `x`/`y`, ENTONCES EL SISTEMA limpiará `x` e `y` a `None`.
- **RF-3 (Renderizado ASS y FFmpeg fiel):** CUANDO se genere el archivo `.ass` de subtítulos (`ass_generator.py`), EL SISTEMA aplicará la posición global configurada:
  - `bottom_safe`, `lower_third`, `center`, `top_safe`: usando alineación y márgenes de zonas seguras consistentes con 16:9 (YouTube) y 9:16 (Reels).
  - `custom`: usando alineación centrada (`Alignment=5`) y etiqueta ASS `{\pos(px,py)}` calculada como `round(x * width)` y `round(y * height)`.
- **RF-4 (Operaciones Core, MCP, REST y CLI):** EL SISTEMA ampliará `set_subtitle_style` (en `editor.py`, herramienta MCP `set_subtitle_style`, endpoint `PATCH /api/subtitles/style`, CLI `videdit subtitle style` y documentación `SKILL.md`) para aceptar los parámetros opcionales `position`, `x` e `y`, guardando en `project.json` con soporte `undo/redo`.
- **RF-5 (Controles de posición en el Inspector UI):** EL SISTEMA mostrará en las vistas de estilo global de subtítulos (pestaña `Subs` y vista `Props` sin selección):
  - Selector de **Posición** (`Inferior segura`, `Tercio inferior`, `Centro`, `Superior segura`, `Personalizada`).
  - Cuando esté en `Personalizada` (o al ajustar fino), controles deslizantes/numéricos para **Horizontal X (%)** (`5%–95%`) y **Vertical Y (%)** (`5%–95%`) con aplicación inmediata o mediante «Actualizar estilo».
- **RF-6 (Arrastre directo del subtítulo sobre la vista previa):** CUANDO haya un subtítulo visible en el reproductor (`burn_in = true` y `playhead` dentro de un subtítulo), EL SISTEMA permitirá arrastrar ese subtítulo directamente con el ratón/puntero sobre el lienzo del video (mostrando coordenadas `X% / Y%` en vivo y acotando a `[0.05, 0.95]`); al soltar (`pointerup`), guardará automáticamente `position = "custom"`, `x`, `y` en el proyecto en un único paso de historial (`undo/redo`).
- **RF-7 (Coincidencia vista previa ↔ render final):** EL SISTEMA renderizará en el reproductor web la misma geometría porcentual para `bottom_safe`, `lower_third`, `center`, `top_safe` y `custom (x, y)` que el generador ASS en FFmpeg.

## Requisitos no funcionales
- **Compatibilidad hacia atrás:** Proyectos existentes sin `position`/`x`/`y` en `subtitles` siguen cargando y renderizando exactamente igual que antes.
- **Rendimiento:** Arrastrar el subtítulo en la vista previa actualiza solo el estilo CSS del nodo durante `pointermove` y realiza una única petición al backend en `pointerup`.
- **Idioma:** Todos los textos, etiquetas y errores en español.

## Casos límite
- Arrastrar el subtítulo hasta el borde del reproductor: acotar `x` e `y` al rango `[0.05, 0.95]` para evitar que el texto desaparezca fuera del encuadre.
- Pasar solo `x` sin `y` (o viceversa) vía MCP/REST: rechazar con error de validación claro en español (HTTP 400 / `ok: false`).
- Cambiar de `custom` de vuelta a `bottom_safe` o `center`: limpiar `x` e `y` a `None` y volver al comportamiento automático de zonas seguras.
- `burn_in = false`: los subtítulos no se muestran en la vista previa ni se queman en el MP4, pero la configuración de posición se conserva en `project.json`.
- Plantillas de estilo (`StyleTemplate` en `templates.py`): mantener compatibilidad con plantillas existentes y opcionalmente preservar `subtitle_position`/`x`/`y` si aplica o mantener compatibilidad sin romper lectura.

## Fuera de alcance
- Posición independiente por cada bloque individual de `SubtitleItem`.
- Animaciones por keyframes o movimiento progresivo de subtítulos entre fotogramas.
- Redimensionamiento libre por esquinas del tamaño de fuente del subtítulo.

## Criterios de finalización
- Pruebas unitarias Python (`pytest`) validando modelo `SubtitlesConfig` (compatibilidad hacia atrás + validación `custom`), generación ASS para los 5 modos (`bottom_safe`, `lower_third`, `center`, `top_safe`, `custom`), `set_subtitle_style` vía core/REST/MCP y render real de fotograma de comprobación (`render_preview_frame`).
- Pruebas unitarias Node (`node --test`) validando el cálculo puro de posición CSS y conversión de arrastre en el escenario (`subtitle_position.ts`).
- Compilación limpia de la UI (`npm --prefix ui run build`) y toda la suite Python (`uv run --no-sync pytest`) + Node en verde.
- Versión actualizada a `0.13.281226` en `pyproject.toml`, `src/videdit/__init__.py`, `ui/package.json` y `ui/src/bridge.ts`.
- `SKILL.md` actualizado documentando los nuevos parámetros de `set_subtitle_style`.
- Documentación de validación en `specs/013_subtitle_position/VALIDATION.md`, `DEV_LOG.md` y `MEMORY.md`.

## Dudas abiertas
- Ninguna (alcance confirmado con el usuario).
