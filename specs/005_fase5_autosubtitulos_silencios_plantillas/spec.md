# Spec 005 — Fase 5: Auto-subtítulos Locales, Corte de Silencios y Plantillas de Estilo

## Contexto y objetivo
Completar la última fase de `DESIGN.md` (`v0.5.<DDMMAA>`) incorporando tres mejoras de productividad 100% locales que aceleran enormemente la creación de videos de YouTube (16:9) e Instagram Reels (9:16): **detección y corte automático de silencios** (mediante el filtro nativo `silencedetect` de FFmpeg, cero dependencias extra), **generación automática de subtítulos en local** (mediante `faster-whisper` con ajuste inteligente de longitud de línea según 16:9 / 9:16) y **plantillas de estilo reutilizables** para aplicar rápidamente la identidad visual propia (fuente, colores, estilo de subtítulos y preset) a cualquier proyecto. Se desarrolla en la rama `spec/005-fase5-autosubtitulos-silencios-plantillas`.

## Usuarios / actores
- **Usuario personal (creador):** elimina pausas muertas con un comando, genera subtítulos automáticamente en local sin subir videos a la nube y guarda/reutiliza sus estilos favoritos.
- **Google Antigravity (agente IA):** dispone de herramientas MCP para limpiar silencios, transcribir subtítulos automáticamente y aplicar plantillas de estilo por instrucción en lenguaje natural.

## Historias de usuario
- **H1:** Como usuario, quiero detectar y recortar automáticamente los silencios largos de un clip hablado (dejando un pequeño margen natural) para conseguir un ritmo ágil tipo YouTube/Reels sin cortar a mano cada pausa.
- **H2:** Como usuario, quiero transcribir automáticamente el audio de mi video en local para generar subtítulos sincronizados y bien partidos en líneas legibles (16:9 o 9:16), pudiendo luego editarlos o quemarlos con `.ass`.
- **H3:** Como usuario, quiero guardar mi combinación favorita de fuente, colores, estilo de subtítulos, posición de texto y transición como una plantilla con nombre para reutilizarla en futuros videos.

## Requisitos funcionales (criterios de aceptación en EARS)

### 1. Detección y corte automático de silencios (FFmpeg `silencedetect`)
- **RF-1:** CUANDO el usuario solicite detectar silencios sobre un archivo multimedia (`detect_silences`) indicando `noise_db` (por defecto `-35.0`) y `min_duration` (por defecto `0.6s`), EL SISTEMA ejecutará FFmpeg con el filtro `silencedetect` y devolverá la lista de intervalos silenciosos y los intervalos activos (con sonido) sin modificar el archivo original.
- **RF-2:** CUANDO el usuario ejecute `remove_clip_silences` sobre un `clip_id` de `video_track` (con `noise_db`, `min_duration` y `padding` por defecto `0.12s`), EL SISTEMA calculará los segmentos activos dentro del rango `[source_in, source_out]` del clip, fusionará segmentos cuyo hueco tras aplicar `padding` se solape y reemplazará el clip por la secuencia de subclips resultantes conservando `fit_mode`, `volume` y `muted`, saneando transiciones afectadas (`sanitize_transitions`).
- **RF-3:** SI el clip no tiene pista de audio, es una imagen, o el audio completo resulta silencioso (0 segmentos activos), ENTONCES EL SISTEMA devolverá un error informativo en español sin eliminar el clip ni corromper `project.json`.

### 2. Auto-subtítulos locales (`faster-whisper`)
- **RF-4:** CUANDO el usuario solicite generar subtítulos automáticamente (`auto_subtitles`) sobre un `media_id` específico o sobre el timeline actual del proyecto (parámetros opcionales: `model` por defecto `"small"`, `language` por defecto `None` para autodetección o `"es"`, `max_chars_per_line` automático según preset: `42` en 16:9 / `22` en 9:16, `append: bool = False`), EL SISTEMA extraerá el audio a WAV temporal 16 kHz mono con FFmpeg, transcribirá localmente con `faster-whisper`, dividirá los textos en bloques legibles de máximo 2 líneas y los cargará en `project.subtitles.items`.
- **RF-5:** EL SISTEMA eliminará siempre el archivo WAV temporal de transcripción en un bloque `finally` y nunca modificará los archivos originales.
- **RF-6:** SI `faster-whisper` no está instalado en el entorno, ENTONCES EL SISTEMA capturará el `ImportError` y devolverá un mensaje claro en español explicando cómo instalar el soporte opcional (`asr`) sin afectar al resto del editor.

### 3. Plantillas de estilo reutilizables
- **RF-7:** CUANDO el usuario guarde una plantilla de estilo (`save_style_template`) con un nombre único (`slug`/identificador), EL SISTEMA almacenará en formato JSON validado (`StyleTemplate`) el preset opcional, estilo de subtítulos (`style_preset`, `burn_in`, `font`), estilo base de texto (`TextStyle` + `TextPosition`) y transición por defecto (`Transition | None`), usando guardado atómico.
- **RF-8:** CUANDO el usuario liste (`list_style_templates`) o elimine (`delete_style_template`) plantillas, EL SISTEMA devolverá el catálogo guardado o eliminará la plantilla indicada (error claro si no existe).
- **RF-9:** CUANDO el usuario aplique una plantilla (`apply_style_template`) a un proyecto (con opciones `apply_preset: bool = False` y `apply_to_existing_texts: bool = True`), EL SISTEMA actualizará `project.subtitles` (estilo y fuente), opcionalmente el preset del proyecto y, si `apply_to_existing_texts=True`, los estilos de los overlays existentes en `text_track`.

### 4. Integración en MCP, CLI, Plugin y documentación
- **RF-10:** EL SISTEMA expondrá estas operaciones como herramientas MCP (`detect_silences`, `remove_clip_silences`, `auto_subtitles`, `save_style_template`, `list_style_templates`, `apply_style_template`, `delete_style_template`) totalmente integradas con `ProjectSession` (`undo`/`redo`).
- **RF-11:** EL SISTEMA expondrá los subcomandos CLI correspondientes en español: `videdit silence detect|cut`, `videdit subtitle auto`, y `videdit template save|list|apply|delete`.
- **RF-12:** EL SISTEMA actualizará `antigravity-plugin/skills/video-editor/SKILL.md` (documentando silencios, auto-subtítulos y plantillas), añadirá `--no-sync` en `mcp_config.json` (evitando bloqueos de `videdit-mcp.exe` en Windows) y actualizará `README.md` (ES/EN) reflejando todas las fases completadas.

## Requisitos no funcionales
- **100% local y privado:** Ni la detección de silencios ni la transcripción con `faster-whisper` envían audio a APIs externas en la nube (solo la descarga inicial única del modelo de Hugging Face si aún no está cacheado localmente).
- **Ligereza:** El núcleo del editor debe seguir funcionando y pasando tests incluso si `faster-whisper` no está instalado; las pruebas unitarias de transcripción deben poder probar la lógica de segmentación y flujo con un backend simulado (*mock*) sin descargar modelos grandes en CI/tests rápidos.
- **Edición no destructiva y reversible:** Todas las operaciones mutadoras soportan `undo`/`redo` en sesión MCP y nunca tocan archivos de entrada.
- **Versionado:** Actualizar `pyproject.toml` y `src/videdit/__init__.py` a `0.5.<DDMMAA>`.

## Casos límite
- Clip sin ningún silencio detectado → `remove_clip_silences` mantiene el clip intacto informando de que no había pausas que recortar.
- Silencio que ocurre exactamente al principio o al final de un clip recortado (`source_in > 0`) → ajustar correctamente los timestamps relativos al rango `[source_in, source_out]` del clip.
- Dos segmentos hablados muy próximos donde `seg1.end + padding >= seg2.start - padding` → fusionarlos en un único subclip limpio para evitar micro-cortes repetidos.
- Transcripción de un segmento largo (> 80 caracteres) → partir automáticamente en sub-bloques proporcionales en tiempo respetando `max_chars_per_line` y máximo 2 líneas por subtítulo.
- Plantilla con nombre vacío, caracteres inválidos o archivo `templates.json` corrupto → error descriptivo en español sin sobrescribir ni perder datos silenciosamente.
- Renderizado de audio del timeline para `auto_subtitles` cuando el proyecto tiene múltiples clips y transiciones `xfade` → extraer el audio compuesto del timeline (respetando cortes y solapamientos) para que los tiempos de los subtítulos coincidan exactamente con el video final.

## Fuera de alcance
- Diarización de múltiples hablantes (*speaker diarization*) o traducción automática entre idiomas.
- Subtítulos animados palabra por palabra (*karaoke word-level highlight* en ASS).
- Editor visual de plantillas dedicado dentro de la UI web (las plantillas se gestionan vía MCP y CLI).

## Criterios de finalización
1. Todos los requisitos funcionales (**RF-1** a **RF-12**) cubiertos con pruebas unitarias e integración en verde (`.venv\Scripts\pytest.exe -v`, 0 warnings):
   - Integración real con FFmpeg generando un clip sintético con tonos intercalados de silencio (`tono → silencio → tono`), ejecutando `detect_silences` y `remove_clip_silences`, y verificando con `ffprobe` que el video resultante recorta los silencios y reduce la duración esperada.
   - Pruebas unitarias de `auto_subtitles` (extracción de audio, segmentación de líneas 16:9 vs 9:16, manejo de `ImportError` cuando falta `faster-whisper` y flujo MCP con `undo`/`redo`).
   - Pruebas unitarias y MCP/CLI del CRUD y aplicación de plantillas de estilo (`StyleTemplate`).
2. Plugin reinstalado localmente (`videdit install-plugin`), `README.md` actualizado (ES/EN), registro en `specs/005_fase5_autosubtitulos_silencios_plantillas/VALIDATION.md`, `MEMORY.md` y `DEV_LOG.md` actualizados.
3. Aprobación del usuario antes de commits, push y merge a `main` con tag `v0.5.<DDMMAA>`.

## Dudas abiertas
*(Todas resueltas el 2026-12-26)*
- **Dependencia `faster-whisper`:** Resuelto — declarada como extra opcional `asr` (`faster-whisper>=1.1`) en `pyproject.toml` e instalada en `.venv` para usar auto-subtítulos locales desde el primer día.
- **Ubicación de plantillas de estilo propias:** Resuelto — almacenamiento global por usuario en `~/.videdit/templates.json` (reutilizables en cualquier proyecto, con ruta sobreescribible en pruebas).
