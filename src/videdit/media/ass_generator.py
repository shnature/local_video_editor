"""Generación de archivos ASS (Advanced SubStation Alpha) para textos y subtítulos."""

from pathlib import Path

from videdit.models.presets import (
    DEFAULT_FONT,
    ProjectPreset,
    SubtitleStylePreset,
    TextPosition,
)
from videdit.models.project import Project, TextOverlay


def hex_to_ass_color(hex_color: str) -> str:
    """Convierte #RRGGBB o #RRGGBBAA a formato ASS &HAABBGGRR (alpha invertido: 00=opaco, FF=transparente)."""
    cleaned = hex_color.lstrip("#").upper()
    rr = cleaned[0:2]
    gg = cleaned[2:4]
    bb = cleaned[4:6]
    if len(cleaned) == 8:
        css_alpha = int(cleaned[6:8], 16)
        ass_alpha = 255 - css_alpha
    else:
        ass_alpha = 0
    return f"&H{ass_alpha:02X}{bb}{gg}{rr}"


def format_ass_timestamp(seconds: float) -> str:
    """Formatea segundos en timestamp ASS H:MM:SS.cc (centésimas)."""
    total_cs = max(0, int(round(seconds * 100)))
    hours, rem = divmod(total_cs, 360_000)
    minutes, rem = divmod(rem, 6_000)
    secs, cs = divmod(rem, 100)
    return f"{hours}:{minutes:02d}:{secs:02d}.{cs:02d}"


def escape_ass_text(text: str) -> str:
    """Escapa caracteres especiales de ASS y convierte saltos de línea a \\N."""
    normalized = text.replace("\r\n", "\n").replace("\r", "\n")
    escaped = (
        normalized.replace("\\", "\\\\")
        .replace("{", r"\{")
        .replace("}", r"\}")
        .replace("\n", r"\N")
    )
    return escaped


def escape_ffmpeg_filter_path(path: Path) -> str:
    """Escapa una ruta de archivo (incluyendo letras de unidad Windows C:/A:) para filtros FFmpeg."""
    posix = path.resolve().as_posix()
    return (
        posix.replace("\\", r"\\")
        .replace(":", r"\:")
        .replace("'", r"\'")
        .replace("[", r"\[")
        .replace("]", r"\]")
    )


def project_needs_ass(project: Project) -> bool:
    """Indica si el proyecto requiere generar y quemar un archivo .ass."""
    has_texts = len(project.text_track) > 0
    has_burned_subs = project.subtitles.burn_in and len(project.subtitles.items) > 0
    return has_texts or has_burned_subs


def _is_vertical_reels(project: Project) -> bool:
    return (
        project.settings.preset == ProjectPreset.INSTAGRAM_REELS
        or project.settings.height > project.settings.width
    )


def _safe_margins(project: Project) -> tuple[int, int]:
    """Devuelve (MarginL, MarginR) respetando zonas seguras (en Reels >= 14% a la derecha)."""
    w = project.settings.width
    if _is_vertical_reels(project):
        margin_l = max(60, int(round(w * 0.075)))  # ~81px en 1080
        margin_r = max(155, int(round(w * 0.148)))  # ~160px (>=14%) en 1080
        return margin_l, margin_r
    margin = max(80, int(round(w * 0.052)))  # ~100px en 1920
    return margin, margin


def _subtitle_position_layout(
    project: Project, default_bottom_ratio_v: float, default_bottom_ratio_h: float
) -> tuple[int, int, int, int, str]:
    """Devuelve (alignment, margin_l, margin_r, margin_v, override_tag) para subtítulos globales."""
    w = project.settings.width
    h = project.settings.height
    margin_l, margin_r = _safe_margins(project)
    vertical = _is_vertical_reels(project)
    subs = project.subtitles

    if subs.position == TextPosition.CUSTOM and subs.x is not None and subs.y is not None:
        px = int(round(subs.x * w))
        py = int(round(subs.y * h))
        return 5, margin_l, margin_r, 0, rf"{{\pos({px},{py})}}"

    if subs.position == TextPosition.TOP_SAFE:
        margin_v = int(round(h * (0.14 if vertical else 0.07)))
        return 8, margin_l, margin_r, margin_v, ""

    if subs.position == TextPosition.CENTER:
        return 5, margin_l, margin_r, 0, ""

    if subs.position == TextPosition.LOWER_THIRD:
        margin_v = int(round(h * (0.28 if vertical else 0.18)))
        return 2, margin_l, margin_r, margin_v, ""

    # TextPosition.BOTTOM_SAFE (por defecto)
    margin_v = int(round(h * (default_bottom_ratio_v if vertical else default_bottom_ratio_h)))
    return 2, margin_l, margin_r, margin_v, ""


def _subtitle_style_line(project: Project) -> tuple[str, str]:
    font = project.subtitles.font or DEFAULT_FONT
    h = project.settings.height
    vertical = _is_vertical_reels(project)

    if project.subtitles.style_preset == SubtitleStylePreset.REELS_BOLD:
        size = max(36, int(round(h * (0.036 if vertical else 0.056))))  # 69px en 1920h, 60px en 1080h
        alignment, margin_l, margin_r, margin_v, override_tag = _subtitle_position_layout(
            project, default_bottom_ratio_v=0.24, default_bottom_ratio_h=0.08
        )
        # BorderStyle=1: contorno grueso negro + ligera sombra
        line = (
            f"Style: Subtitle,{font},{size},&H00FFFFFF,&H00FFFFFF,&H00000000,&H64000000,"
            f"-1,0,0,0,100,100,0,0,1,5,2,{alignment},{margin_l},{margin_r},{margin_v},1"
        )
        return line, override_tag

    # SubtitleStylePreset.YOUTUBE_CLASSIC
    size = max(32, int(round(h * (0.029 if vertical else 0.048))))  # 52px en 1080h
    alignment, margin_l, margin_r, margin_v, override_tag = _subtitle_position_layout(
        project, default_bottom_ratio_v=0.23, default_bottom_ratio_h=0.06
    )
    # BorderStyle=3: caja de fondo semitransparente oscura (en libass, OutlineColour es el color de la caja)
    line = (
        f"Style: Subtitle,{font},{size},&H00FFFFFF,&H00FFFFFF,&H66000000,&H66000000,"
        f"0,0,0,0,100,100,0,0,3,10,0,{alignment},{margin_l},{margin_r},{margin_v},1"
    )
    return line, override_tag


def _text_position_layout(project: Project, overlay: TextOverlay) -> tuple[int, int, int, int, str]:
    """Devuelve (alignment, margin_l, margin_r, margin_v, override_tag) para un TextOverlay."""
    w = project.settings.width
    h = project.settings.height
    margin_l, margin_r = _safe_margins(project)
    vertical = _is_vertical_reels(project)

    if overlay.position == TextPosition.CUSTOM and overlay.x is not None and overlay.y is not None:
        px = int(round(overlay.x * w))
        py = int(round(overlay.y * h))
        return 5, margin_l, margin_r, 0, rf"{{\pos({px},{py})}}"

    if overlay.position == TextPosition.TOP_SAFE:
        margin_v = int(round(h * (0.14 if vertical else 0.07)))  # >=12% en Reels
        return 8, margin_l, margin_r, margin_v, ""

    if overlay.position == TextPosition.CENTER:
        return 5, margin_l, margin_r, 0, ""

    if overlay.position == TextPosition.LOWER_THIRD:
        margin_v = int(round(h * (0.28 if vertical else 0.18)))  # >=22% en Reels
        return 2, margin_l, margin_r, margin_v, ""

    # TextPosition.BOTTOM_SAFE
    margin_v = int(round(h * (0.235 if vertical else 0.08)))  # >=22% en Reels
    return 2, margin_l, margin_r, margin_v, ""


def _text_style_line(project: Project, overlay: TextOverlay) -> tuple[str, str]:
    """Devuelve (style_line, override_tag) para un TextOverlay."""
    h = project.settings.height
    vertical = _is_vertical_reels(project)
    style = overlay.style

    font_size = style.size or max(36, int(round(h * (0.036 if vertical else 0.058))))
    primary = hex_to_ass_color(style.color)
    bold_flag = -1 if style.bold else 0
    alignment, margin_l, margin_r, margin_v, override_tag = _text_position_layout(project, overlay)

    if style.bg_color:
        border_style = 3
        box_color = hex_to_ass_color(style.bg_color)
        outline_color = box_color
        back_color = box_color
        outline_w = max(8.0, style.outline_width)
        shadow = 0
    else:
        border_style = 1
        outline_color = hex_to_ass_color(style.outline_color)
        back_color = "&H64000000"
        outline_w = style.outline_width
        shadow = 2 if outline_w > 0 else 0

    style_name = f"Text_{overlay.id}"
    line = (
        f"Style: {style_name},{style.font},{font_size},{primary},{primary},{outline_color},{back_color},"
        f"{bold_flag},0,0,0,100,100,0,0,{border_style},{outline_w:.1f},{shadow},{alignment},"
        f"{margin_l},{margin_r},{margin_v},1"
    )
    return line, override_tag


def generate_ass_content(project: Project) -> str:
    """Genera el contenido completo del archivo .ass combinando text_track y subtitles."""
    w = project.settings.width
    h = project.settings.height

    sub_style_line, sub_override_tag = _subtitle_style_line(project)

    header = [
        "[Script Info]",
        "ScriptType: v4.00+",
        f"PlayResX: {w}",
        f"PlayResY: {h}",
        "WrapStyle: 0",
        "ScaledBorderAndShadow: yes",
        "",
        "[V4+ Styles]",
        (
            "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, "
            "Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, "
            "Shadow, Alignment, MarginL, MarginR, MarginV, Encoding"
        ),
        sub_style_line,
    ]

    events = [
        "",
        "[Events]",
        "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text",
    ]

    # Capa 0: subtítulos (si burn_in=True)
    if project.subtitles.burn_in:
        ordered_subs = sorted(project.subtitles.items, key=lambda s: (s.start, s.end, s.id))
        for item in ordered_subs:
            start_ts = format_ass_timestamp(item.start)
            end_ts = format_ass_timestamp(item.end)
            text = f"{sub_override_tag}{escape_ass_text(item.text)}"
            events.append(f"Dialogue: 0,{start_ts},{end_ts},Subtitle,,0,0,0,,{text}")

    # Capa 1: textos en pantalla (siempre encima de subtítulos)
    for overlay in project.text_track:
        style_line, override_tag = _text_style_line(project, overlay)
        header.append(style_line)
        start_ts = format_ass_timestamp(overlay.start)
        end_ts = format_ass_timestamp(overlay.end)
        text = f"{override_tag}{escape_ass_text(overlay.text)}"
        events.append(f"Dialogue: 1,{start_ts},{end_ts},Text_{overlay.id},,0,0,0,,{text}")

    return "\n".join(header + events) + "\n"


def write_ass_file(project: Project, target_path: Path) -> Path:
    """Escribe el archivo .ass en UTF-8 y devuelve la ruta resuelta."""
    path = Path(target_path).resolve()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(generate_ass_content(project), encoding="utf-8", newline="\n")
    return path
