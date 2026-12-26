# MEMORY.md — Editor de Video Local (Antigravity)
Memoria del proyecto entre sesiones. Máximo ~50 líneas: resume o elimina lo que ya no aporte.

## Estado actual
- **Fases 1 (`v0.1.261226`), 2 (`v0.2.261226`) y 3 (`v0.3.261226`) completadas, validadas y en `main`** (merge `bb39fce`, tag `v0.3.261226`, 30 tests en verde, plugin instalado localmente).
- **Fase 4 (`v0.4.261226`) implementada y validada** en rama `spec/004-fase4-interfaz-visual-ligera` (32 tests en verde; servidor FastAPI `Range`/WS, UI single-file `492 kB`, MCP App `ui://videdit/editor.html` + `open_editor_ui` y plugin actualizado); pendiente aprobación para commit/push y merge a `main`.
- Entorno: `uv 0.13.12` (`.venv` Python 3.12.12), `Gyan.FFmpeg 9.1`, `Node v26.15.0` / `npm 11.21.3`.

## Decisiones (y por qué)
- **Enfoque AI-First (`project.json` + Servidor MCP + Skill):** permite que Google Antigravity edite directamente de forma determinista y no destructiva, sin automatización frágil de GUI.
- **Stack ligero y local (Python 3.11+ + FFmpeg/FFprobe):** evita Electron y dependencias pesadas; FFmpeg cubre todo el procesado multimedia local.
- **Textos y subtítulos vía formato ASS + filtro `ass` de FFmpeg:** más limpio, estilizable (YouTube 16:9 / Reels 9:16) y fiable en Windows que encadenar filtros `drawtext`.
- **UI híbrida ligera (MCP App en Side Pane + web `localhost`):** permite previsualizar y ajustar cortes/textos manualmente sincronizado con el agente.
- **Alcance MVP acotado:** solo importar media, cortar/dividir/reordenar clips, transiciones simples, textos, subtítulos y exportar 16:9 / 9:16.
- **Spec-Driven Development ligero:** cada fase de `DESIGN.md` sigue `spec.md` (plantilla `SpecDrivenDev_/spec_plantilla.md`) → `PLAN.md` → Implementación → Validación, guardado en `specs/<Nombre_spec>/`.
- **Entorno y rutas (Fase 1):** gestión con `uv`; `ffmpeg`/`ffprobe` instalados en sistema (con fallback env/WinGet); rutas de media relativas dentro del proyecto y absolutas fuera.
- **Git y versionado:** una rama por spec, merge a `main` solo tras validar, commits con aprobación previa + `git push` automático tras cada commit aprobado; versión `0.<n>.<DDMMAA>`.
- **Fuentes y transiciones (Fase 2):** `Segoe UI` por defecto + soporte para catálogo de fuentes Windows y carpeta `fonts/` (`fontsdir`); transiciones que queden inválidas al editar clips se limpian automáticamente con aviso.

## Aprendizajes y errores a evitar
- En Windows, tras instalar `Gyan.FFmpeg` con `winget`, las sesiones abiertas pueden no tener aún recargado el `PATH`; `binaries.py` incluye fallback automático a `%LOCALAPPDATA%\Microsoft\WinGet\Links` y `Packages`.
- Para encadenar `xfade` sin errores de timebase entre clips de distinto origen, normalizar siempre con `settb=AVTB` tras `fps`/`format=yuv420p`; en `ass=filename='...'` en Windows escapar `:` como `\:` sobre ruta POSIX.
- En `mcp 2.x` (`mcp==2.4.1`), `FastMCP` fue renombrado a `MCPServer` (`from mcp.server.mcpserver import MCPServer`) y `call_tool()` devuelve un `CallToolResult` con `.structuredContent`.

## Próximos pasos
- Tras aprobación del usuario: comitear/pushear Fase 4 en `spec/004-fase4-interfaz-visual-ligera`, mergear a `main` (`v0.4.261226`) y actualizar `README.md` si se desea (MVP de Fases 1–4 completo).
