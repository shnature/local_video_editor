"""Interfaz de línea de comandos (CLI) en español para videdit."""

import argparse
from pathlib import Path
import sys

from videdit.core.editor import (
    add_audio_clip,
    add_clip,
    add_image_overlay,
    add_subtitle,
    add_text,
    create_project,
    export_srt,
    get_project_summary,
    import_media,
    import_srt,
    move_clip,
    remove_audio_clip,
    remove_clip,
    remove_clip_silences,
    remove_image_overlay,
    remove_subtitle,
    remove_text,
    remove_transition,
    set_project_preset,
    set_subtitle_style,
    set_transition,
    split_clip,
    trim_clip,
    update_audio_clip,
    update_clip,
    update_image_overlay,
    update_subtitle,
    update_text,
)
from videdit.core.storage import load_project, save_project
from videdit.core.templates import (
    apply_style_template,
    delete_style_template,
    list_style_templates,
    save_style_template,
)
from videdit.exceptions import VidEditError
from videdit.mcp_server.plugin_installer import install_antigravity_plugin
from videdit.media.fonts import list_available_fonts
from videdit.media.preview import render_preview_frame
from videdit.media.probe import probe_media
from videdit.media.renderer import render_project
from videdit.media.silence import detect_silences
from videdit.media.transcribe import generate_auto_subtitles
from videdit.models.presets import (
    DEFAULT_FONT,
    DEFAULT_TRANSITION_DURATION,
    AudioTrackKind,
    FitMode,
    ImagePosition,
    ProjectPreset,
    RenderQuality,
    SubtitleStylePreset,
    TextPosition,
    TransitionType,
)


def _print_warnings(warnings: list[str]) -> None:
    for msg in warnings:
        print(f"Aviso: {msg}")


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="videdit",
        description="Editor de video local ligero para YouTube (16:9) e Instagram Reels (9:16).",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    # init
    p_init = sub.add_parser("init", help="Crea un nuevo archivo de proyecto (project.json).")
    p_init.add_argument("project", type=Path, help="Ruta del archivo project.json a crear.")
    p_init.add_argument(
        "--preset",
        choices=[p.value for p in ProjectPreset],
        default=ProjectPreset.YOUTUBE_1080P.value,
        help="Preset de resolución (por defecto: youtube_1080p).",
    )
    p_init.add_argument("--fps", type=int, choices=[30, 60], default=30, help="Fotogramas por segundo.")
    p_init.add_argument("--name", type=str, default=None, help="Nombre del proyecto.")

    # preset
    p_preset = sub.add_parser("preset", help="Cambia el preset de un proyecto existente.")
    p_preset.add_argument("project", type=Path, help="Ruta del archivo project.json.")
    p_preset.add_argument(
        "--preset",
        required=True,
        choices=[p.value for p in ProjectPreset],
        help="Nuevo preset de resolución.",
    )
    p_preset.add_argument("--fps", type=int, choices=[30, 60], default=None, help="Nuevos FPS (opcional).")

    # inspect
    p_inspect = sub.add_parser("inspect", help="Inspecciona los metadatos de un archivo multimedia.")
    p_inspect.add_argument("file", type=Path, help="Ruta del archivo de video, imagen o audio.")

    # fonts
    p_fonts = sub.add_parser("fonts", help="Lista las fuentes disponibles (sistema y carpeta fonts/).")
    p_fonts.add_argument("--project", type=Path, default=None, help="Proyecto opcional para detectar fonts/ local.")

    # media
    p_media = sub.add_parser("media", help="Gestiona la biblioteca de media del proyecto.")
    sub_media = p_media.add_subparsers(dest="media_command", required=True)

    p_media_add = sub_media.add_parser("add", help="Importa un archivo multimedia al proyecto.")
    p_media_add.add_argument("project", type=Path, help="Ruta del archivo project.json.")
    p_media_add.add_argument("file", type=Path, help="Ruta del archivo multimedia a importar.")

    p_media_list = sub_media.add_parser("list", help="Lista los archivos multimedia importados.")
    p_media_list.add_argument("project", type=Path, help="Ruta del archivo project.json.")

    # clip
    p_clip = sub.add_parser("clip", help="Edita los clips en la línea de tiempo (video_track).")
    sub_clip = p_clip.add_subparsers(dest="clip_command", required=True)

    p_clip_add = sub_clip.add_parser("add", help="Añade un clip al timeline.")
    p_clip_add.add_argument("project", type=Path, help="Ruta del archivo project.json.")
    p_clip_add.add_argument("media_id", type=str, help="ID del recurso multimedia (p. ej. m1).")
    p_clip_add.add_argument("--in", dest="source_in", type=float, default=0.0, help="Inicio en segundos.")
    p_clip_add.add_argument("--out", dest="source_out", type=float, default=None, help="Fin en segundos.")
    p_clip_add.add_argument("--duration", type=float, default=None, help="Duración en segundos (útil para imágenes).")
    p_clip_add.add_argument(
        "--fit",
        choices=[f.value for f in FitMode],
        default=FitMode.COVER.value,
        help="Modo de encuadre (por defecto: cover).",
    )
    p_clip_add.add_argument("--volume", type=float, default=1.0, help="Volumen del clip (0.0 a 2.0).")
    p_clip_add.add_argument("--muted", action="store_true", help="Silenciar el audio del clip.")
    p_clip_add.add_argument("--fade-in", type=float, default=0.0, help="Duración de fade in en segundos.")
    p_clip_add.add_argument("--fade-out", type=float, default=0.0, help="Duración de fade out en segundos.")
    p_clip_add.add_argument("--index", type=int, default=None, help="Posición donde insertar el clip.")

    p_clip_trim = sub_clip.add_parser("trim", help="Recorta inicio y/o fin de un clip.")
    p_clip_trim.add_argument("project", type=Path, help="Ruta del archivo project.json.")
    p_clip_trim.add_argument("clip_id", type=str, help="ID del clip (p. ej. c1).")
    p_clip_trim.add_argument("--in", dest="source_in", type=float, default=None, help="Nuevo inicio en segundos.")
    p_clip_trim.add_argument("--out", dest="source_out", type=float, default=None, help="Nuevo fin en segundos.")

    p_clip_split = sub_clip.add_parser("split", help="Divide un clip en dos en el segundo indicado.")
    p_clip_split.add_argument("project", type=Path, help="Ruta del archivo project.json.")
    p_clip_split.add_argument("clip_id", type=str, help="ID del clip a dividir.")
    p_clip_split.add_argument("--at", dest="at_seconds", type=float, required=True, help="Segundo relativo al clip.")

    p_clip_move = sub_clip.add_parser("move", help="Mueve un clip a otra posición en el timeline.")
    p_clip_move.add_argument("project", type=Path, help="Ruta del archivo project.json.")
    p_clip_move.add_argument("clip_id", type=str, help="ID del clip a mover.")
    p_clip_move.add_argument("--to", dest="to_index", type=int, required=True, help="Índice destino (0..N-1).")

    p_clip_update = sub_clip.add_parser("update", help="Actualiza encuadre, audio o fades de un clip.")
    p_clip_update.add_argument("project", type=Path, help="Ruta del archivo project.json.")
    p_clip_update.add_argument("clip_id", type=str, help="ID del clip.")
    p_clip_update.add_argument("--fit", choices=[f.value for f in FitMode], default=None, help="Nuevo modo de encuadre.")
    p_clip_update.add_argument("--volume", type=float, default=None, help="Nuevo volumen (0.0 a 2.0).")
    p_clip_update.add_argument("--fade-in", type=float, default=None, help="Nuevo fade in en segundos.")
    p_clip_update.add_argument("--fade-out", type=float, default=None, help="Nuevo fade out en segundos.")
    mute_group = p_clip_update.add_mutually_exclusive_group()
    mute_group.add_argument("--muted", action="store_true", help="Silenciar el clip.")
    mute_group.add_argument("--unmuted", action="store_true", help="Activar el audio del clip.")

    p_clip_remove = sub_clip.add_parser("remove", help="Elimina un clip del timeline.")
    p_clip_remove.add_argument("project", type=Path, help="Ruta del archivo project.json.")
    p_clip_remove.add_argument("clip_id", type=str, help="ID del clip a eliminar.")

    # transition
    p_trans = sub.add_parser("transition", help="Configura transiciones entre clips consecutivos.")
    sub_trans = p_trans.add_subparsers(dest="transition_command", required=True)

    p_trans_set = sub_trans.add_parser("set", help="Asigna una transición saliente a un clip.")
    p_trans_set.add_argument("project", type=Path, help="Ruta del archivo project.json.")
    p_trans_set.add_argument("clip_id", type=str, help="ID del clip de salida (no puede ser el último).")
    p_trans_set.add_argument(
        "--type",
        dest="transition_type",
        choices=[t.value for t in TransitionType],
        default=TransitionType.CROSSFADE.value,
        help="Tipo de transición (por defecto: crossfade).",
    )
    p_trans_set.add_argument(
        "--duration",
        type=float,
        default=DEFAULT_TRANSITION_DURATION,
        help="Duración en segundos (0.1 a 2.0).",
    )

    p_trans_rm = sub_trans.add_parser("remove", help="Elimina la transición saliente de un clip.")
    p_trans_rm.add_argument("project", type=Path, help="Ruta del archivo project.json.")
    p_trans_rm.add_argument("clip_id", type=str, help="ID del clip.")

    # audio
    p_audio = sub.add_parser("audio", help="Gestiona la pista de audio secundaria (música/narración).")
    sub_audio = p_audio.add_subparsers(dest="audio_command", required=True)

    p_audio_add = sub_audio.add_parser("add", help="Añade un clip a audio_track.")
    p_audio_add.add_argument("project", type=Path, help="Ruta del archivo project.json.")
    p_audio_add.add_argument("media_id", type=str, help="ID del recurso de audio o video con audio.")
    p_audio_add.add_argument("--start-at", type=float, default=0.0, help="Instante de inicio en el timeline (s).")
    p_audio_add.add_argument("--in", dest="source_in", type=float, default=0.0, help="Inicio en el archivo fuente (s).")
    p_audio_add.add_argument("--out", dest="source_out", type=float, default=None, help="Fin en el archivo fuente (s).")
    p_audio_add.add_argument("--volume", type=float, default=0.2, help="Volumen (por defecto: 0.2).")
    p_audio_add.add_argument("--fade-in", type=float, default=0.0, help="Fade in en segundos.")
    p_audio_add.add_argument("--fade-out", type=float, default=0.0, help="Fade out en segundos.")
    p_audio_add.add_argument("--muted", action="store_true", help="Silenciar este clip de audio.")
    p_audio_add.add_argument(
        "--track",
        choices=[t.value for t in AudioTrackKind],
        default=AudioTrackKind.AUDIO.value,
        help="Carril de audio: 'audio' (voz/efectos) o 'music' (música de fondo).",
    )
    p_audio_add.add_argument("--loop", action="store_true", help="Repetir en bucle hasta el final del video.")

    p_audio_upd = sub_audio.add_parser("update", help="Actualiza un clip de audio_track.")
    p_audio_upd.add_argument("project", type=Path, help="Ruta del archivo project.json.")
    p_audio_upd.add_argument("audio_id", type=str, help="ID del clip de audio (p. ej. a1).")
    p_audio_upd.add_argument("--start-at", type=float, default=None, help="Nuevo inicio en el timeline (s).")
    p_audio_upd.add_argument("--in", dest="source_in", type=float, default=None, help="Nuevo inicio fuente (s).")
    p_audio_upd.add_argument("--out", dest="source_out", type=float, default=None, help="Nuevo fin fuente (s).")
    p_audio_upd.add_argument("--volume", type=float, default=None, help="Nuevo volumen.")
    p_audio_upd.add_argument("--fade-in", type=float, default=None, help="Nuevo fade in (s).")
    p_audio_upd.add_argument("--fade-out", type=float, default=None, help="Nuevo fade out (s).")
    p_audio_upd.add_argument("--track", choices=[t.value for t in AudioTrackKind], default=None, help="Cambiar carril (audio/music).")
    amute = p_audio_upd.add_mutually_exclusive_group()
    amute.add_argument("--muted", action="store_true", help="Silenciar.")
    amute.add_argument("--unmuted", action="store_true", help="Activar audio.")
    aloop = p_audio_upd.add_mutually_exclusive_group()
    aloop.add_argument("--loop", action="store_true", help="Activar repetición en bucle.")
    aloop.add_argument("--no-loop", action="store_true", help="Desactivar repetición en bucle.")

    p_audio_rm = sub_audio.add_parser("remove", help="Elimina un clip de audio_track.")
    p_audio_rm.add_argument("project", type=Path, help="Ruta del archivo project.json.")
    p_audio_rm.add_argument("audio_id", type=str, help="ID del clip de audio.")

    p_audio_list = sub_audio.add_parser("list", help="Lista los clips en audio_track.")
    p_audio_list.add_argument("project", type=Path, help="Ruta del archivo project.json.")

    # image (overlays)
    p_img = sub.add_parser("image", help="Gestiona imágenes superpuestas sobre el video (image_track).")
    sub_img = p_img.add_subparsers(dest="image_command", required=True)

    p_img_add = sub_img.add_parser("add", help="Añade una imagen superpuesta a image_track.")
    p_img_add.add_argument("project", type=Path, help="Ruta del archivo project.json.")
    p_img_add.add_argument("media_id", type=str, help="ID del recurso de imagen importado.")
    p_img_add.add_argument("--start", type=float, required=True, help="Segundo de aparición.")
    p_img_add.add_argument("--end", type=float, required=True, help="Segundo de desaparición.")
    p_img_add.add_argument(
        "--position",
        choices=[p.value for p in ImagePosition],
        default=ImagePosition.CENTER.value,
        help="Posición en zona segura (por defecto: center).",
    )
    p_img_add.add_argument("--x", type=float, default=None, help="Coordenada X relativa (0.0 a 1.0).")
    p_img_add.add_argument("--y", type=float, default=None, help="Coordenada Y relativa (0.0 a 1.0).")
    p_img_add.add_argument("--scale", type=float, default=0.35, help="Ancho relativo (0.06 a 1.0, defecto: 0.35).")
    p_img_add.add_argument("--opacity", type=float, default=1.0, help="Opacidad (0.0 a 1.0, defecto: 1.0).")

    p_img_upd = sub_img.add_parser("update", help="Actualiza una imagen superpuesta.")
    p_img_upd.add_argument("project", type=Path, help="Ruta del archivo project.json.")
    p_img_upd.add_argument("image_id", type=str, help="ID de la imagen (p. ej. img1).")
    p_img_upd.add_argument("--start", type=float, default=None, help="Nuevo inicio.")
    p_img_upd.add_argument("--end", type=float, default=None, help="Nuevo fin.")
    p_img_upd.add_argument("--position", choices=[p.value for p in ImagePosition], default=None, help="Nueva posición.")
    p_img_upd.add_argument("--x", type=float, default=None, help="Nueva X relativa.")
    p_img_upd.add_argument("--y", type=float, default=None, help="Nueva Y relativa.")
    p_img_upd.add_argument("--scale", type=float, default=None, help="Nueva escala.")
    p_img_upd.add_argument("--opacity", type=float, default=None, help="Nueva opacidad.")

    p_img_rm = sub_img.add_parser("remove", help="Elimina una imagen superpuesta de image_track.")
    p_img_rm.add_argument("project", type=Path, help="Ruta del archivo project.json.")
    p_img_rm.add_argument("image_id", type=str, help="ID de la imagen.")

    p_img_list = sub_img.add_parser("list", help="Lista las imágenes superpuestas en image_track.")
    p_img_list.add_argument("project", type=Path, help="Ruta del archivo project.json.")

    # text
    p_text = sub.add_parser("text", help="Gestiona overlays de texto en pantalla (text_track).")
    sub_text = p_text.add_subparsers(dest="text_command", required=True)

    p_text_add = sub_text.add_parser("add", help="Añade un texto en pantalla.")
    p_text_add.add_argument("project", type=Path, help="Ruta del archivo project.json.")
    p_text_add.add_argument("--text", required=True, help="Contenido del texto.")
    p_text_add.add_argument("--start", type=float, required=True, help="Segundo de aparición.")
    p_text_add.add_argument("--end", type=float, required=True, help="Segundo de desaparición.")
    p_text_add.add_argument(
        "--position",
        choices=[p.value for p in TextPosition],
        default=TextPosition.TOP_SAFE.value,
        help="Posición (por defecto: top_safe).",
    )
    p_text_add.add_argument("--x", type=float, default=None, help="Coordenada X relativa (0.0 a 1.0).")
    p_text_add.add_argument("--y", type=float, default=None, help="Coordenada Y relativa (0.0 a 1.0).")
    p_text_add.add_argument("--font", type=str, default=DEFAULT_FONT, help=f"Fuente (por defecto: {DEFAULT_FONT}).")
    p_text_add.add_argument("--size", type=int, default=None, help="Tamaño de fuente (px).")
    p_text_add.add_argument("--color", type=str, default="#FFFFFF", help="Color del texto (#RRGGBB[AA]).")
    p_text_add.add_argument("--outline-color", type=str, default="#000000", help="Color del contorno.")
    p_text_add.add_argument("--outline-width", type=float, default=3.0, help="Grosor del contorno.")
    p_text_add.add_argument("--bg-color", type=str, default=None, help="Color de caja de fondo (#RRGGBB[AA]).")
    p_text_add.add_argument("--no-bold", action="store_true", help="Desactivar negrita.")

    p_text_upd = sub_text.add_parser("update", help="Actualiza un texto existente.")
    p_text_upd.add_argument("project", type=Path, help="Ruta del archivo project.json.")
    p_text_upd.add_argument("text_id", type=str, help="ID del texto (p. ej. t1).")
    p_text_upd.add_argument("--text", type=str, default=None, help="Nuevo texto.")
    p_text_upd.add_argument("--start", type=float, default=None, help="Nuevo inicio.")
    p_text_upd.add_argument("--end", type=float, default=None, help="Nuevo fin.")
    p_text_upd.add_argument("--position", choices=[p.value for p in TextPosition], default=None, help="Nueva posición.")
    p_text_upd.add_argument("--x", type=float, default=None, help="Nueva X relativa.")
    p_text_upd.add_argument("--y", type=float, default=None, help="Nueva Y relativa.")
    p_text_upd.add_argument("--font", type=str, default=None, help="Nueva fuente.")
    p_text_upd.add_argument("--size", type=int, default=None, help="Nuevo tamaño.")
    p_text_upd.add_argument("--color", type=str, default=None, help="Nuevo color.")
    p_text_upd.add_argument("--bg-color", type=str, default=None, help="Nuevo color de fondo.")
    p_text_upd.add_argument("--clear-bg", action="store_true", help="Quitar caja de fondo.")

    p_text_rm = sub_text.add_parser("remove", help="Elimina un texto de text_track.")
    p_text_rm.add_argument("project", type=Path, help="Ruta del archivo project.json.")
    p_text_rm.add_argument("text_id", type=str, help="ID del texto.")

    p_text_list = sub_text.add_parser("list", help="Lista los textos en text_track.")
    p_text_list.add_argument("project", type=Path, help="Ruta del archivo project.json.")

    # subtitle
    p_sub = sub.add_parser("subtitle", help="Gestiona subtítulos (.srt y estilo visual .ass).")
    sub_sub = p_sub.add_subparsers(dest="subtitle_command", required=True)

    p_sub_imp = sub_sub.add_parser("import", help="Importa subtítulos desde un archivo .srt.")
    p_sub_imp.add_argument("project", type=Path, help="Ruta del archivo project.json.")
    p_sub_imp.add_argument("srt_file", type=Path, help="Ruta del archivo .srt.")
    p_sub_imp.add_argument("--append", action="store_true", help="Añadir en lugar de reemplazar los existentes.")

    p_sub_exp = sub_sub.add_parser("export", help="Exporta los subtítulos actuales a un archivo .srt.")
    p_sub_exp.add_argument("project", type=Path, help="Ruta del archivo project.json.")
    p_sub_exp.add_argument("--out", dest="output", type=Path, required=True, help="Ruta de salida .srt.")

    p_sub_add = sub_sub.add_parser("add", help="Añade un bloque individual de subtítulo.")
    p_sub_add.add_argument("project", type=Path, help="Ruta del archivo project.json.")
    p_sub_add.add_argument("--start", type=float, required=True, help="Inicio (s).")
    p_sub_add.add_argument("--end", type=float, required=True, help="Fin (s).")
    p_sub_add.add_argument("--text", required=True, help="Texto del subtítulo.")

    p_sub_upd = sub_sub.add_parser("update", help="Edita un bloque de subtítulo.")
    p_sub_upd.add_argument("project", type=Path, help="Ruta del archivo project.json.")
    p_sub_upd.add_argument("subtitle_id", type=str, help="ID del subtítulo (p. ej. s1).")
    p_sub_upd.add_argument("--start", type=float, default=None, help="Nuevo inicio (s).")
    p_sub_upd.add_argument("--end", type=float, default=None, help="Nuevo fin (s).")
    p_sub_upd.add_argument("--text", type=str, default=None, help="Nuevo texto.")

    p_sub_rm = sub_sub.add_parser("remove", help="Elimina un bloque de subtítulo.")
    p_sub_rm.add_argument("project", type=Path, help="Ruta del archivo project.json.")
    p_sub_rm.add_argument("subtitle_id", type=str, help="ID del subtítulo.")

    p_sub_style = sub_sub.add_parser("style", help="Configura el preset, fuente o burn-in de subtítulos.")
    p_sub_style.add_argument("project", type=Path, help="Ruta del archivo project.json.")
    p_sub_style.add_argument(
        "--preset",
        choices=[s.value for s in SubtitleStylePreset],
        default=None,
        help="Preset visual (youtube_classic o reels_bold).",
    )
    p_sub_style.add_argument("--font", type=str, default=None, help="Fuente personalizada para subtítulos.")
    p_sub_style.add_argument(
        "--position",
        choices=[p.value for p in TextPosition],
        default=None,
        help="Posición global de subtítulos (bottom_safe, lower_third, center, top_safe, custom).",
    )
    p_sub_style.add_argument("--x", type=float, default=None, help="Coordenada horizontal relativa 0.0–1.0 (para custom).")
    p_sub_style.add_argument("--y", type=float, default=None, help="Coordenada vertical relativa 0.0–1.0 (para custom).")
    burn_grp = p_sub_style.add_mutually_exclusive_group()
    burn_grp.add_argument("--burn-in", action="store_true", help="Quemar subtítulos en el video.")
    burn_grp.add_argument("--no-burn-in", action="store_true", help="No quemar subtítulos al renderizar.")

    p_sub_list = sub_sub.add_parser("list", help="Lista los subtítulos del proyecto.")
    p_sub_list.add_argument("project", type=Path, help="Ruta del archivo project.json.")

    p_sub_auto = sub_sub.add_parser(
        "auto", help="Genera subtítulos automáticamente en local usando faster-whisper."
    )
    p_sub_auto.add_argument("project", type=Path, help="Ruta del archivo project.json.")
    p_sub_auto.add_argument("--media", dest="media_id", type=str, default=None, help="ID de media opcional (si se omite usa el timeline).")
    p_sub_auto.add_argument("--model", dest="model_size", type=str, default="small", help="Modelo Whisper (tiny, base, small, medium).")
    p_sub_auto.add_argument("--language", type=str, default=None, help="Código de idioma (ej. es, en) o vacío para autodetectar.")
    p_sub_auto.add_argument("--max-chars", type=int, default=None, help="Máximo de caracteres por línea.")
    p_sub_auto.add_argument("--append", action="store_true", help="Añadir a los subtítulos existentes.")

    # silence
    p_sil = sub.add_parser("silence", help="Detecta y recorta silencios automáticamente con FFmpeg.")
    sub_sil = p_sil.add_subparsers(dest="silence_command", required=True)

    p_sil_det = sub_sil.add_parser("detect", help="Detecta intervalos silenciosos en un archivo.")
    p_sil_det.add_argument("file", type=Path, help="Archivo multimedia a analizar.")
    p_sil_det.add_argument("--noise-db", type=float, default=-35.0, help="Umbral de silencio en dB (por defecto: -35.0).")
    p_sil_det.add_argument("--min-duration", type=float, default=0.6, help="Duración mínima del silencio en s (por defecto: 0.6).")

    p_sil_cut = sub_sil.add_parser("cut", help="Recorta silencios largos de un clip en video_track.")
    p_sil_cut.add_argument("project", type=Path, help="Ruta del archivo project.json.")
    p_sil_cut.add_argument("clip_id", type=str, help="ID del clip (p. ej. c1).")
    p_sil_cut.add_argument("--noise-db", type=float, default=-35.0, help="Umbral de silencio en dB.")
    p_sil_cut.add_argument("--min-duration", type=float, default=0.6, help="Duración mínima del silencio (s).")
    p_sil_cut.add_argument("--padding", type=float, default=0.12, help="Margen natural antes/después de hablar (s).")

    # template
    p_tpl = sub.add_parser("template", help="Gestiona plantillas de estilo globales (~/.videdit/templates.json).")
    sub_tpl = p_tpl.add_subparsers(dest="template_command", required=True)

    p_tpl_save = sub_tpl.add_parser("save", help="Guarda el estilo del proyecto actual como plantilla.")
    p_tpl_save.add_argument("project", type=Path, help="Ruta del archivo project.json.")
    p_tpl_save.add_argument("name", type=str, help="Nombre único de la plantilla (sin espacios).")
    p_tpl_save.add_argument("--description", type=str, default="", help="Descripción opcional.")

    sub_tpl.add_parser("list", help="Lista todas las plantillas guardadas.")

    p_tpl_apply = sub_tpl.add_parser("apply", help="Aplica una plantilla guardada a un proyecto.")
    p_tpl_apply.add_argument("project", type=Path, help="Ruta del archivo project.json.")
    p_tpl_apply.add_argument("name", type=str, help="Nombre de la plantilla.")
    p_tpl_apply.add_argument("--apply-preset", action="store_true", help="Aplicar también el preset/resolución de la plantilla.")
    p_tpl_apply.add_argument("--keep-texts", action="store_true", help="No modificar estilos de los textos ya existentes.")

    p_tpl_del = sub_tpl.add_parser("delete", help="Elimina una plantilla guardada.")
    p_tpl_del.add_argument("name", type=str, help="Nombre de la plantilla a eliminar.")

    # preview
    p_prev = sub.add_parser("preview", help="Extrae un fotograma de verificación en un segundo dado.")
    p_prev.add_argument("project", type=Path, help="Ruta del archivo project.json.")
    p_prev.add_argument("--at", dest="at_seconds", type=float, required=True, help="Segundo del timeline.")
    p_prev.add_argument("--out", dest="output", type=Path, required=True, help="Archivo imagen de salida (.png/.jpg).")

    # summary
    p_summary = sub.add_parser("summary", help="Muestra el resumen del proyecto y su línea de tiempo.")
    p_summary.add_argument("project", type=Path, help="Ruta del archivo project.json.")

    # render
    p_render = sub.add_parser("render", help="Renderiza el proyecto a un archivo MP4.")
    p_render.add_argument("project", type=Path, help="Ruta del archivo project.json.")
    p_render.add_argument("--out", dest="output", type=Path, required=True, help="Ruta del archivo MP4 de salida.")
    p_render.add_argument(
        "--quality",
        choices=[q.value for q in RenderQuality],
        default=RenderQuality.STANDARD.value,
        help="Perfil de calidad (por defecto: standard).",
    )

    # mcp
    sub.add_parser("mcp", help="Inicia el servidor MCP de videdit (transporte stdio para Google Antigravity).")

    # ui
    p_ui = sub.add_parser("ui", help="Abre la interfaz visual ligera (Timeline + Reproductor) en el navegador local.")
    p_ui.add_argument("project", type=Path, help="Ruta del archivo project.json.")
    p_ui.add_argument("--host", type=str, default="127.0.0.1", help="Host local (por defecto: 127.0.0.1).")
    p_ui.add_argument("--port", type=int, default=8765, help="Puerto local (por defecto: 8765).")
    p_ui.add_argument("--no-open", action="store_true", help="No abrir automáticamente el navegador.")

    # install-plugin
    p_inst = sub.add_parser(
        "install-plugin",
        help="Instala o actualiza el plugin local-video-editor en Google Antigravity.",
    )
    p_inst.add_argument(
        "--target",
        type=Path,
        default=None,
        help="Carpeta destino opcional (por defecto: ~/.gemini/config/plugins/local-video-editor).",
    )

    return parser


def _dispatch(args: argparse.Namespace) -> None:
    if args.command == "init":
        project = create_project(
            project_path=args.project,
            preset=ProjectPreset(args.preset),
            name=args.name,
            fps=args.fps,
        )
        print(
            f"Proyecto '{project.name}' creado en {args.project} "
            f"({project.settings.preset.value}: {project.settings.width}x{project.settings.height} @ {project.settings.fps}fps)."
        )
        return

    if args.command == "preset":
        project = load_project(args.project)
        set_project_preset(project, ProjectPreset(args.preset), fps=args.fps)
        save_project(project, args.project)
        print(
            f"Preset actualizado a {project.settings.preset.value} "
            f"({project.settings.width}x{project.settings.height} @ {project.settings.fps}fps)."
        )
        return

    if args.command == "inspect":
        asset = probe_media(args.file)
        dims = f"{asset.width}x{asset.height}" if asset.width and asset.height else "N/A"
        dur = f"{asset.duration:.2f}s" if asset.duration is not None else "N/A (imagen)"
        fps = f"{asset.fps:.2f}" if asset.fps is not None else "N/A"
        audio = "sí" if asset.has_audio else "no"
        print(
            f"Archivo: {args.file}\n"
            f"  Tipo: {asset.type.value}\n"
            f"  Duración: {dur}\n"
            f"  Resolución: {dims}\n"
            f"  FPS: {fps}\n"
            f"  Audio: {audio}\n"
            f"  Rotación: {asset.rotation}°"
        )
        return

    if args.command == "fonts":
        info = list_available_fonts(args.project)
        print(f"Fuente por defecto: {info['default'][0]}")
        print("Fuentes del sistema disponibles:")
        for font in info["system"]:
            print(f"  - {font}")
        if info["custom"]:
            print(f"Fuentes personalizadas ({info['custom_dir'][0]}):")
            for font in info["custom"]:
                print(f"  - {font}")
        else:
            print("Fuentes personalizadas: ninguna (puedes añadir archivos .ttf/.otf en una carpeta 'fonts/').")
        return

    if args.command == "media":
        project = load_project(args.project)
        if args.media_command == "add":
            media_id, asset, created = import_media(project, args.project, args.file)
            if created:
                save_project(project, args.project)
                print(f"Importado como '{media_id}': {asset.path} ({asset.type.value})")
            else:
                print(f"Ya estaba importado como '{media_id}': {asset.path}")
            return
        if args.media_command == "list":
            if not project.media:
                print("El proyecto no tiene archivos multimedia importados.")
                return
            for media_id, asset in project.media.items():
                dur = f"{asset.duration:.2f}s" if asset.duration is not None else "imagen"
                dims = f"{asset.width}x{asset.height}" if asset.width and asset.height else "-"
                print(f"  {media_id}: [{asset.type.value}] {asset.path} ({dims}, {dur})")
            return

    if args.command == "clip":
        project = load_project(args.project)
        warnings: list[str] = []
        if args.clip_command == "add":
            clip = add_clip(
                project=project,
                media_id=args.media_id,
                source_in=args.source_in,
                source_out=args.source_out,
                duration=args.duration,
                fit_mode=FitMode(args.fit),
                volume=args.volume,
                muted=args.muted,
                fade_in=args.fade_in,
                fade_out=args.fade_out,
                index=args.index,
                warnings_out=warnings,
            )
            save_project(project, args.project)
            print(
                f"Clip '{clip.id}' añadido ({clip.media_id}: {clip.source_in:.2f}s–{clip.source_out:.2f}s, "
                f"encuadre={clip.fit_mode.value})."
            )
            _print_warnings(warnings)
            return
        if args.clip_command == "trim":
            clip = trim_clip(
                project,
                args.clip_id,
                source_in=args.source_in,
                source_out=args.source_out,
                warnings_out=warnings,
            )
            save_project(project, args.project)
            print(f"Clip '{clip.id}' recortado a {clip.source_in:.2f}s–{clip.source_out:.2f}s.")
            _print_warnings(warnings)
            return
        if args.clip_command == "split":
            first, second = split_clip(project, args.clip_id, at_seconds=args.at_seconds, warnings_out=warnings)
            save_project(project, args.project)
            print(
                f"Clip dividido en '{first.id}' ({first.source_in:.2f}s–{first.source_out:.2f}s) "
                f"y '{second.id}' ({second.source_in:.2f}s–{second.source_out:.2f}s)."
            )
            _print_warnings(warnings)
            return
        if args.clip_command == "move":
            move_clip(project, args.clip_id, to_index=args.to_index, warnings_out=warnings)
            save_project(project, args.project)
            print(f"Clip '{args.clip_id}' movido a la posición {args.to_index}.")
            _print_warnings(warnings)
            return
        if args.clip_command == "update":
            muted_val: bool | None = None
            if args.muted:
                muted_val = True
            elif args.unmuted:
                muted_val = False
            clip = update_clip(
                project,
                args.clip_id,
                fit_mode=FitMode(args.fit) if args.fit else None,
                volume=args.volume,
                muted=muted_val,
                fade_in=args.fade_in,
                fade_out=args.fade_out,
            )
            save_project(project, args.project)
            print(
                f"Clip '{clip.id}' actualizado (encuadre={clip.fit_mode.value}, "
                f"volumen={clip.volume}, silenciado={clip.muted}, fades={clip.fade_in:.2f}s/{clip.fade_out:.2f}s)."
            )
            return
        if args.clip_command == "remove":
            removed = remove_clip(project, args.clip_id, warnings_out=warnings)
            save_project(project, args.project)
            print(f"Clip '{removed.id}' eliminado de video_track.")
            _print_warnings(warnings)
            return

    if args.command == "transition":
        project = load_project(args.project)
        if args.transition_command == "set":
            trans = set_transition(
                project,
                args.clip_id,
                transition_type=TransitionType(args.transition_type),
                duration=args.duration,
            )
            save_project(project, args.project)
            print(f"Transición '{trans.type.value}' ({trans.duration:.2f}s) aplicada al salir de '{args.clip_id}'.")
            return
        if args.transition_command == "remove":
            remove_transition(project, args.clip_id)
            save_project(project, args.project)
            print(f"Transición eliminada de '{args.clip_id}'.")
            return

    if args.command == "audio":
        project = load_project(args.project)
        if args.audio_command == "add":
            ac = add_audio_clip(
                project,
                args.media_id,
                track=AudioTrackKind(args.track),
                start_at=args.start_at,
                source_in=args.source_in,
                source_out=args.source_out,
                volume=args.volume,
                muted=args.muted,
                loop=args.loop,
                fade_in=args.fade_in,
                fade_out=args.fade_out,
            )
            save_project(project, args.project)
            print(
                f"Audio '{ac.id}' añadido ({ac.media_id}, carril={ac.track.value}, loop={ac.loop}, "
                f"inicio={ac.start_at:.2f}s, dur={ac.duration:.2f}s, vol={ac.volume})."
            )
            return
        if args.audio_command == "update":
            muted_val = True if args.muted else (False if args.unmuted else None)
            loop_val = True if args.loop else (False if args.no_loop else None)
            ac = update_audio_clip(
                project,
                args.audio_id,
                track=AudioTrackKind(args.track) if args.track else None,
                start_at=args.start_at,
                source_in=args.source_in,
                source_out=args.source_out,
                volume=args.volume,
                muted=muted_val,
                loop=loop_val,
                fade_in=args.fade_in,
                fade_out=args.fade_out,
            )
            save_project(project, args.project)
            print(
                f"Audio '{ac.id}' actualizado (carril={ac.track.value}, loop={ac.loop}, "
                f"inicio={ac.start_at:.2f}s, vol={ac.volume}, silenciado={ac.muted})."
            )
            return
        if args.audio_command == "remove":
            removed = remove_audio_clip(project, args.audio_id)
            save_project(project, args.project)
            print(f"Audio '{removed.id}' eliminado de audio_track.")
            return
        if args.audio_command == "list":
            if not project.audio_track:
                print("El proyecto no tiene clips en audio_track.")
                return
            for ac in project.audio_track:
                mute_tag = " [silenciado]" if ac.muted else ""
                loop_tag = " [loop]" if ac.loop else ""
                print(
                    f"  {ac.id} ({ac.media_id}) [{ac.track.value}]: inicio={ac.start_at:.2f}s, "
                    f"origen={ac.source_in:.2f}s–{ac.source_out:.2f}s, vol={ac.volume}{loop_tag}{mute_tag}"
                )
            return

    if args.command == "image":
        project = load_project(args.project)
        if args.image_command == "add":
            ov = add_image_overlay(
                project,
                media_id=args.media_id,
                start=args.start,
                end=args.end,
                position=ImagePosition(args.position),
                x=args.x,
                y=args.y,
                scale=args.scale,
                opacity=args.opacity,
            )
            save_project(project, args.project)
            print(
                f"Imagen '{ov.id}' añadida ({ov.media_id}, {ov.start:.2f}s–{ov.end:.2f}s, "
                f"pos={ov.position.value}, escala={ov.scale})."
            )
            return
        if args.image_command == "update":
            ov = update_image_overlay(
                project,
                args.image_id,
                start=args.start,
                end=args.end,
                position=ImagePosition(args.position) if args.position else None,
                x=args.x,
                y=args.y,
                scale=args.scale,
                opacity=args.opacity,
            )
            save_project(project, args.project)
            print(f"Imagen '{ov.id}' actualizada ({ov.start:.2f}s–{ov.end:.2f}s, pos={ov.position.value}).")
            return
        if args.image_command == "remove":
            removed = remove_image_overlay(project, args.image_id)
            save_project(project, args.project)
            print(f"Imagen '{removed.id}' eliminada de image_track.")
            return
        if args.image_command == "list":
            if not project.image_track:
                print("El proyecto no tiene imágenes superpuestas en image_track.")
                return
            for ov in project.image_track:
                print(
                    f"  {ov.id} ({ov.media_id}): {ov.start:.2f}s–{ov.end:.2f}s "
                    f"[{ov.position.value}, escala={ov.scale}, opacidad={ov.opacity}]"
                )
            return

    if args.command == "text":
        project = load_project(args.project)
        if args.text_command == "add":
            ov = add_text(
                project,
                text=args.text,
                start=args.start,
                end=args.end,
                position=TextPosition(args.position),
                x=args.x,
                y=args.y,
                font=args.font,
                size=args.size,
                color=args.color,
                outline_color=args.outline_color,
                outline_width=args.outline_width,
                bg_color=args.bg_color,
                bold=not args.no_bold,
            )
            save_project(project, args.project)
            print(f"Texto '{ov.id}' añadido ({ov.start:.2f}s–{ov.end:.2f}s, pos={ov.position.value}): {ov.text}")
            return
        if args.text_command == "update":
            ov = update_text(
                project,
                args.text_id,
                text=args.text,
                start=args.start,
                end=args.end,
                position=TextPosition(args.position) if args.position else None,
                x=args.x,
                y=args.y,
                font=args.font,
                size=args.size,
                color=args.color,
                bg_color=args.bg_color,
                clear_bg_color=args.clear_bg,
            )
            save_project(project, args.project)
            print(f"Texto '{ov.id}' actualizado ({ov.start:.2f}s–{ov.end:.2f}s): {ov.text}")
            return
        if args.text_command == "remove":
            removed = remove_text(project, args.text_id)
            save_project(project, args.project)
            print(f"Texto '{removed.id}' eliminado de text_track.")
            return
        if args.text_command == "list":
            if not project.text_track:
                print("El proyecto no tiene textos en text_track.")
                return
            for ov in project.text_track:
                print(
                    f"  {ov.id}: {ov.start:.2f}s–{ov.end:.2f}s [{ov.position.value}, {ov.style.font}] \"{ov.text}\""
                )
            return

    if args.command == "subtitle":
        project = load_project(args.project)
        if args.subtitle_command == "import":
            items = import_srt(project, args.srt_file, append=args.append)
            save_project(project, args.project)
            print(f"Importados {len(items)} subtítulos desde {args.srt_file}.")
            return
        if args.subtitle_command == "export":
            out_path = export_srt(project, args.output)
            print(f"Exportados {len(project.subtitles.items)} subtítulos a {out_path}.")
            return
        if args.subtitle_command == "add":
            item = add_subtitle(project, start=args.start, end=args.end, text=args.text)
            save_project(project, args.project)
            print(f"Subtítulo '{item.id}' añadido ({item.start:.2f}s–{item.end:.2f}s): {item.text}")
            return
        if args.subtitle_command == "update":
            item = update_subtitle(project, args.subtitle_id, start=args.start, end=args.end, text=args.text)
            save_project(project, args.project)
            print(f"Subtítulo '{item.id}' actualizado ({item.start:.2f}s–{item.end:.2f}s): {item.text}")
            return
        if args.subtitle_command == "remove":
            removed = remove_subtitle(project, args.subtitle_id)
            save_project(project, args.project)
            print(f"Subtítulo '{removed.id}' eliminado.")
            return
        if args.subtitle_command == "style":
            burn_val = True if args.burn_in else (False if args.no_burn_in else None)
            set_subtitle_style(
                project,
                style_preset=SubtitleStylePreset(args.preset) if args.preset else None,
                burn_in=burn_val,
                font=args.font,
                position=TextPosition(args.position) if args.position else None,
                x=args.x,
                y=args.y,
            )
            save_project(project, args.project)
            pos_info = project.subtitles.position.value
            if project.subtitles.position == TextPosition.CUSTOM:
                pos_info += f" ({project.subtitles.x}, {project.subtitles.y})"
            print(
                f"Estilo de subtítulos actualizado: preset={project.subtitles.style_preset.value}, "
                f"burn_in={project.subtitles.burn_in}, fuente={project.subtitles.font or DEFAULT_FONT}, "
                f"posición={pos_info}."
            )
            return
        if args.subtitle_command == "list":
            print(
                f"Subtítulos (preset={project.subtitles.style_preset.value}, "
                f"burn_in={project.subtitles.burn_in}, fuente={project.subtitles.font or DEFAULT_FONT}):"
            )
            if not project.subtitles.items:
                print("  (sin subtítulos)")
                return
            for item in project.subtitles.items:
                print(f"  {item.id}: {item.start:.2f}s–{item.end:.2f}s \"{item.text}\"")
            return
        if args.subtitle_command == "auto":
            items, lang = generate_auto_subtitles(
                project,
                args.project,
                media_id=args.media_id,
                model_size=args.model_size,
                language=args.language,
                max_chars_per_line=args.max_chars,
                append=args.append,
            )
            save_project(project, args.project)
            print(
                f"Generados {len(items)} subtítulos automáticamente "
                f"(idioma={lang or 'desconocido'}, modelo={args.model_size})."
            )
            return

    if args.command == "silence":
        if args.silence_command == "detect":
            report = detect_silences(args.file, noise_db=args.noise_db, min_duration=args.min_duration)
            print(
                f"Análisis de silencios ({args.file.name}, {report.duration:.2f}s): "
                f"{len(report.silences)} silencios, {len(report.speech_segments)} segmentos con sonido."
            )
            for s in report.silences:
                print(f"  Silencio: {s.start:.2f}s–{s.end:.2f}s ({s.duration:.2f}s)")
            return
        if args.silence_command == "cut":
            project = load_project(args.project)
            warnings: list[str] = []
            clips, silences_cut = remove_clip_silences(
                project,
                args.project,
                clip_id=args.clip_id,
                noise_db=args.noise_db,
                min_duration=args.min_duration,
                padding=args.padding,
                warnings_out=warnings,
            )
            save_project(project, args.project)
            print(
                f"Silencios recortados en '{args.clip_id}': {silences_cut} pausas eliminadas -> "
                f"{len(clips)} clip(s) resultantes."
            )
            _print_warnings(warnings)
            return

    if args.command == "template":
        if args.template_command == "save":
            project = load_project(args.project)
            tpl = save_style_template(project, name=args.name, description=args.description)
            print(f"Plantilla '{tpl.name}' guardada correctamente.")
            return
        if args.template_command == "list":
            templates = list_style_templates()
            if not templates:
                print("No hay plantillas de estilo guardadas.")
                return
            for tpl in templates:
                desc = f" — {tpl.description}" if tpl.description else ""
                print(
                    f"  {tpl.name}: subtítulos={tpl.subtitle_style.value} ({tpl.subtitle_font}), "
                    f"texto={tpl.text_style.font}{desc}"
                )
            return
        if args.template_command == "apply":
            project = load_project(args.project)
            tpl = apply_style_template(
                project,
                name=args.name,
                apply_preset=args.apply_preset,
                apply_to_existing_texts=not args.keep_texts,
            )
            save_project(project, args.project)
            print(f"Plantilla '{tpl.name}' aplicada a {args.project}.")
            return
        if args.template_command == "delete":
            removed = delete_style_template(args.name)
            print(f"Plantilla '{removed.name}' eliminada.")
            return

    if args.command == "preview":
        project = load_project(args.project)
        frame_path = render_preview_frame(
            project=project,
            project_path=args.project,
            at_seconds=args.at_seconds,
            output_path=args.output,
        )
        print(f"Fotograma extraído en {args.at_seconds:.2f}s -> {frame_path}")
        return

    if args.command == "summary":
        project = load_project(args.project)
        summary = get_project_summary(project)
        print(
            f"Proyecto: {summary['name']} (v{summary['version']})\n"
            f"Preset: {summary['preset']} ({summary['width']}x{summary['height']} @ {summary['fps']}fps)\n"
            f"Media: {summary['media_count']} | Clips: {summary['clip_count']} | "
            f"Audio extra: {summary['audio_clip_count']} | Textos: {summary['text_count']} | "
            f"Subtítulos: {summary['subtitle_count']} ({summary['subtitle_style']}) | "
            f"Duración total: {summary['total_duration']:.2f}s"
        )
        for c in summary["clips"]:
            mute_tag = " [silenciado]" if c["muted"] else ""
            trans_tag = (
                f" -> [{c['transition_out']['type']} {c['transition_out']['duration']:.2f}s]"
                if c["transition_out"]
                else ""
            )
            print(
                f"  [{c['index']}] {c['id']} ({c['media_id']}) "
                f"timeline {c['timeline_start']:.2f}s–{c['timeline_end']:.2f}s "
                f"(origen {c['source_in']:.2f}s–{c['source_out']:.2f}s, "
                f"encuadre={c['fit_mode']}, vol={c['volume']}{mute_tag}){trans_tag}"
            )
        return

    if args.command == "render":
        project = load_project(args.project)
        result = render_project(
            project=project,
            project_path=args.project,
            output_path=args.output,
            quality=RenderQuality(args.quality),
        )
        print(
            f"Render completado: {result.output_path} "
            f"({result.width}x{result.height} @ {result.fps}fps, {result.duration:.2f}s)."
        )
        return

    if args.command == "mcp":
        from videdit.mcp_server.server import main as run_mcp_main

        run_mcp_main()
        return

    if args.command == "ui":
        from videdit.server.runner import run_ui_server

        run_ui_server(
            project_path=args.project,
            host=args.host,
            port=args.port,
            open_browser=not args.no_open,
        )
        return

    if args.command == "install-plugin":
        dest = install_antigravity_plugin(target_dir=args.target)
        print(f"Plugin 'local-video-editor' instalado correctamente en: {dest}")
        print("Actívalo en Antigravity desde Customizations / Plugins.")
        return


def main(argv: list[str] | None = None) -> int:
    parser = _build_parser()
    args = parser.parse_args(argv)
    try:
        _dispatch(args)
        return 0
    except VidEditError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
