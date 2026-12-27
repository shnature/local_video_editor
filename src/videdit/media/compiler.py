"""Compilador de Project a comandos FFmpeg (transiciones xfade, audio_track y capa ASS)."""

from pathlib import Path

from videdit.core.storage import resolve_media_path
from videdit.core.timeline import compute_timeline
from videdit.exceptions import RenderError
from videdit.media.ass_generator import escape_ffmpeg_filter_path
from videdit.media.binaries import find_binary
from videdit.models.presets import (
    QUALITY_PROFILES,
    XFADE_MAP,
    FitMode,
    ImagePosition,
    MediaType,
    RenderQuality,
)
from videdit.models.project import ImageOverlay, Project


def _video_filter_for_clip(
    idx: int,
    duration: float,
    width: int,
    height: int,
    fps: int,
    fit_mode: FitMode,
    background_color: str,
    fade_in: float = 0.0,
    fade_out: float = 0.0,
) -> str:
    base = f"[{idx}:v]trim=duration={duration:.6f},setpts=PTS-STARTPTS"

    fade_parts: list[str] = []
    if fade_in > 0:
        fade_parts.append(f"fade=t=in:st=0:d={fade_in:.6f}")
    if fade_out > 0:
        st_out = max(0.0, duration - fade_out)
        fade_parts.append(f"fade=t=out:st={st_out:.6f}:d={fade_out:.6f}")
    fade_chain = ("," + ",".join(fade_parts)) if fade_parts else ""

    # settb=AVTB garantiza timebase uniforme requerido por xfade entre clips con fuentes distintas.
    norm = f"setsar=1,fps={fps},format=yuv420p{fade_chain},settb=AVTB[v{idx}]"

    if fit_mode == FitMode.COVER:
        return (
            f"{base},"
            f"scale={width}:{height}:force_original_aspect_ratio=increase,"
            f"crop={width}:{height},"
            f"{norm}"
        )

    if fit_mode == FitMode.FIT:
        return (
            f"{base},"
            f"scale={width}:{height}:force_original_aspect_ratio=decrease,"
            f"pad={width}:{height}:(ow-iw)/2:(oh-ih)/2:color={background_color},"
            f"{norm}"
        )

    # FitMode.BLUR_BG
    return (
        f"{base},split=2[bg{idx}][fg{idx}];"
        f"[bg{idx}]scale={width}:{height}:force_original_aspect_ratio=increase,"
        f"crop={width}:{height},gblur=sigma=25[bgb{idx}];"
        f"[fg{idx}]scale={width}:{height}:force_original_aspect_ratio=decrease[fgs{idx}];"
        f"[bgb{idx}][fgs{idx}]overlay=(W-w)/2:(H-h)/2,{norm}"
    )


def _audio_filter_for_clip(
    idx: int,
    duration: float,
    has_active_audio: bool,
    volume: float,
    fade_in: float = 0.0,
    fade_out: float = 0.0,
) -> str:
    if has_active_audio:
        fade_parts: list[str] = []
        if fade_in > 0:
            fade_parts.append(f"afade=t=in:st=0:d={fade_in:.6f}")
        if fade_out > 0:
            st_out = max(0.0, duration - fade_out)
            fade_parts.append(f"afade=t=out:st={st_out:.6f}:d={fade_out:.6f}")
        fade_chain = ("," + ",".join(fade_parts)) if fade_parts else ""
        return (
            f"[{idx}:a]atrim=duration={duration:.6f},asetpts=PTS-STARTPTS,"
            f"aformat=sample_rates=48000:channel_layouts=stereo,"
            f"volume={volume:.4f}{fade_chain},"
            f"apad=whole_dur={duration:.6f},atrim=duration={duration:.6f}[a{idx}]"
        )
    return f"anullsrc=r=48000:cl=stereo:d={duration:.6f}[a{idx}]"


def _ass_filter_expr(ass_path: Path, fonts_dir: Path | None = None) -> str:
    escaped_ass = escape_ffmpeg_filter_path(ass_path)
    if fonts_dir is not None:
        escaped_fonts = escape_ffmpeg_filter_path(fonts_dir)
        return f"ass=filename='{escaped_ass}':fontsdir='{escaped_fonts}'"
    return f"ass=filename='{escaped_ass}'"


def _image_overlay_coords(ov: ImageOverlay, width: int, height: int) -> tuple[str, str]:
    """Devuelve expresiones FFmpeg (x, y) respetando zonas seguras 16:9 / 9:16."""
    is_vertical = height > width
    left_px = int(round(width * (0.075 if is_vertical else 0.05)))
    right_px = int(round(width * (0.148 if is_vertical else 0.05)))
    top_px = int(round(height * (0.14 if is_vertical else 0.06)))
    bottom_px = int(round(height * (0.24 if is_vertical else 0.08)))

    if ov.position == ImagePosition.CUSTOM and ov.x is not None and ov.y is not None:
        cx = int(round(width * ov.x))
        cy = int(round(height * ov.y))
        return f"max(0,min(W-w,{cx}-w/2))", f"max(0,min(H-h,{cy}-h/2))"
    if ov.position == ImagePosition.TOP_SAFE:
        return "(W-w)/2", str(top_px)
    if ov.position == ImagePosition.BOTTOM_SAFE:
        return "(W-w)/2", f"H-h-{bottom_px}"
    if ov.position == ImagePosition.TOP_LEFT:
        return str(left_px), str(top_px)
    if ov.position == ImagePosition.TOP_RIGHT:
        return f"W-w-{right_px}", str(top_px)
    if ov.position == ImagePosition.BOTTOM_LEFT:
        return str(left_px), f"H-h-{bottom_px}"
    if ov.position == ImagePosition.BOTTOM_RIGHT:
        return f"W-w-{right_px}", f"H-h-{bottom_px}"
    return "(W-w)/2", "(H-h)/2"


def build_video_graph(
    project: Project,
    project_path: Path,
    include_audio: bool,
    output_path: Path | None = None,
    ass_path: Path | None = None,
    fonts_dir: Path | None = None,
) -> tuple[list[str], list[str], str, str | None, float]:
    """Construye entradas y filter_complex para video_track (+ audio opcional y ASS)."""
    if not project.video_track:
        raise RenderError("No se puede renderizar un proyecto vacío (video_track no tiene clips).")

    resolved_output = Path(output_path).resolve() if output_path is not None else None
    slots, total_duration = compute_timeline(project)

    input_args: list[str] = []
    filter_parts: list[str] = []

    width = project.settings.width
    height = project.settings.height
    fps = project.settings.fps
    bg_color = project.settings.background_color
    n_clips = len(project.video_track)

    for idx, clip in enumerate(project.video_track):
        asset = project.media.get(clip.media_id)
        if asset is None:
            raise RenderError(
                f"El clip '{clip.id}' referencia un media_id inexistente: '{clip.media_id}'."
            )

        resolved_input = resolve_media_path(asset.path, project_path)
        if not resolved_input.is_file():
            raise RenderError(
                f"Falta el archivo multimedia del clip '{clip.id}': {resolved_input}"
            )
        if resolved_output is not None and resolved_input == resolved_output:
            raise RenderError(
                f"La ruta de salida no puede coincidir con un archivo de entrada: {resolved_output}"
            )

        dur = clip.duration
        if asset.type == MediaType.IMAGE:
            input_args.extend(["-loop", "1", "-t", f"{dur:.6f}", "-i", str(resolved_input)])
        else:
            input_args.extend(
                ["-ss", f"{clip.source_in:.6f}", "-t", f"{dur:.6f}", "-i", str(resolved_input)]
            )

        filter_parts.append(
            _video_filter_for_clip(
                idx=idx,
                duration=dur,
                width=width,
                height=height,
                fps=fps,
                fit_mode=clip.fit_mode,
                background_color=bg_color,
                fade_in=clip.fade_in,
                fade_out=clip.fade_out,
            )
        )

        if include_audio:
            has_active_audio = (
                asset.type == MediaType.VIDEO
                and asset.has_audio
                and not clip.muted
                and clip.volume > 0
            )
            filter_parts.append(
                _audio_filter_for_clip(
                    idx=idx,
                    duration=dur,
                    has_active_audio=has_active_audio,
                    volume=clip.volume,
                    fade_in=clip.fade_in,
                    fade_out=clip.fade_out,
                )
            )

    has_transitions = any(s.transition_out_type is not None for s in slots)
    audio_label: str | None = "[abase]" if include_audio else None

    if n_clips == 1:
        video_label = "[v0]"
        if include_audio:
            audio_label = "[a0]"
    elif not has_transitions:
        if include_audio:
            concat_inputs = "".join(f"[v{i}][a{i}]" for i in range(n_clips))
            filter_parts.append(f"{concat_inputs}concat=n={n_clips}:v=1:a=1[vbase][abase]")
            video_label = "[vbase]"
            audio_label = "[abase]"
        else:
            concat_inputs = "".join(f"[v{i}]" for i in range(n_clips))
            filter_parts.append(f"{concat_inputs}concat=n={n_clips}:v=1:a=0[vbase]")
            video_label = "[vbase]"
    else:
        cur_v = "[v0]"
        cur_a = "[a0]"
        cur_dur = slots[0].duration

        for idx in range(1, n_clips):
            prev_slot = slots[idx - 1]
            cur_slot = slots[idx]
            next_v = f"[vstep{idx}]" if idx < n_clips - 1 else "[vbase]"
            next_a = f"[astep{idx}]" if idx < n_clips - 1 else "[abase]"

            if prev_slot.transition_out_type is not None and prev_slot.transition_out_duration > 0:
                t_dur = prev_slot.transition_out_duration
                xf_name = XFADE_MAP[prev_slot.transition_out_type]
                offset = max(0.0, round(cur_dur - t_dur, 6))
                filter_parts.append(
                    f"{cur_v}[v{idx}]xfade=transition={xf_name}:duration={t_dur:.6f}:offset={offset:.6f}{next_v}"
                )
                if include_audio:
                    filter_parts.append(
                        f"{cur_a}[a{idx}]acrossfade=d={t_dur:.6f}:c1=tri:c2=tri{next_a}"
                    )
                cur_dur = round(cur_dur + cur_slot.duration - t_dur, 6)
            else:
                if include_audio:
                    filter_parts.append(
                        f"{cur_v}{cur_a}[v{idx}][a{idx}]concat=n=2:v=1:a=1{next_v}{next_a}"
                    )
                else:
                    filter_parts.append(f"{cur_v}[v{idx}]concat=n=2:v=1:a=0{next_v}")
                cur_dur = round(cur_dur + cur_slot.duration, 6)

            cur_v = next_v
            cur_a = next_a

        video_label = "[vbase]"
        if include_audio:
            audio_label = "[abase]"

    # Capa opcional de imágenes superpuestas (image_track), siempre debajo de textos y subtítulos ASS
    next_input_idx = n_clips
    for img_i, ov in enumerate(project.image_track):
        asset = project.media.get(ov.media_id)
        if asset is None:
            raise RenderError(
                f"La imagen superpuesta '{ov.id}' referencia un media_id inexistente: '{ov.media_id}'."
            )
        if asset.type != MediaType.IMAGE:
            raise RenderError(
                f"La imagen superpuesta '{ov.id}' debe referenciar un recurso de tipo imagen ('{ov.media_id}')."
            )
        resolved_img = resolve_media_path(asset.path, project_path)
        if not resolved_img.is_file():
            raise RenderError(
                f"Falta el archivo de imagen de '{ov.id}': {resolved_img}"
            )
        if resolved_output is not None and resolved_img == resolved_output:
            raise RenderError(
                f"La ruta de salida no puede coincidir con un archivo de entrada: {resolved_output}"
            )

        input_args.extend(["-i", str(resolved_img)])
        target_w = max(2, int(round(width * ov.scale)))
        img_chain = [
            f"[{next_input_idx}:v]scale={target_w}:-2:force_original_aspect_ratio=decrease",
            "format=rgba",
        ]
        if ov.opacity < 1.0:
            img_chain.append(f"colorchannelmixer=aa={ov.opacity:.4f}")
        img_label = f"[imgo{img_i}]"
        filter_parts.append(",".join(img_chain) + img_label)

        x_expr, y_expr = _image_overlay_coords(ov, width, height)
        next_v_label = f"[vimg{img_i}]"
        filter_parts.append(
            f"{video_label}{img_label}overlay=x={x_expr}:y={y_expr}:"
            f"enable='between(t,{ov.start:.6f},{ov.end:.6f})':eof_action=repeat{next_v_label}"
        )
        video_label = next_v_label
        next_input_idx += 1

    # Capa opcional de textos y subtítulos .ass
    if ass_path is not None:
        ass_expr = _ass_filter_expr(ass_path, fonts_dir=fonts_dir)
        filter_parts.append(f"{video_label}{ass_expr},format=yuv420p[vout]")
        final_video_label = "[vout]"
    else:
        if video_label != "[vout]":
            filter_parts.append(f"{video_label}format=yuv420p[vout]")
            final_video_label = "[vout]"
        else:
            final_video_label = video_label

    return input_args, filter_parts, final_video_label, audio_label, total_duration


def build_render_command(
    project: Project,
    project_path: Path,
    output_path: Path,
    quality: RenderQuality = RenderQuality.STANDARD,
    ffmpeg_bin: Path | None = None,
    ass_path: Path | None = None,
    fonts_dir: Path | None = None,
) -> list[str]:
    """Compila el proyecto completo (video_track, transiciones, audio_track y ASS) a comando FFmpeg."""
    binary = ffmpeg_bin or find_binary("ffmpeg")
    resolved_output = Path(output_path).resolve()

    input_args, filter_parts, final_v, base_a, total_duration = build_video_graph(
        project=project,
        project_path=project_path,
        include_audio=True,
        output_path=resolved_output,
        ass_path=ass_path,
        fonts_dir=fonts_dir,
    )
    assert base_a is not None

    # Mezcla opcional de pista de audio secundaria (audio_track: audio + music)
    next_input_idx = len(project.video_track) + len(project.image_track)
    aux_labels: list[str] = []

    for aux_idx, aclip in enumerate(project.audio_track):
        if aclip.muted or aclip.volume <= 0:
            continue

        asset = project.media.get(aclip.media_id)
        if asset is None:
            raise RenderError(
                f"El clip de audio '{aclip.id}' referencia un media_id inexistente: '{aclip.media_id}'."
            )
        resolved_audio = resolve_media_path(asset.path, project_path)
        if not resolved_audio.is_file():
            raise RenderError(
                f"Falta el archivo de audio del clip '{aclip.id}': {resolved_audio}"
            )
        if resolved_audio == resolved_output:
            raise RenderError(
                f"La ruta de salida no puede coincidir con un archivo de entrada: {resolved_output}"
            )

        dur = aclip.duration
        input_args.extend(
            ["-ss", f"{aclip.source_in:.6f}", "-t", f"{dur:.6f}", "-i", str(resolved_audio)]
        )

        if aclip.loop:
            eff_dur = max(0.01, round(total_duration - aclip.start_at, 6))
            chain = [
                f"[{next_input_idx}:a]atrim=duration={dur:.6f}",
                "asetpts=PTS-STARTPTS",
                "aformat=sample_rates=48000:channel_layouts=stereo",
                "aloop=loop=-1:size=2000000000",
                f"atrim=duration={eff_dur:.6f}",
                "asetpts=PTS-STARTPTS",
                f"volume={aclip.volume:.4f}",
            ]
        else:
            eff_dur = dur
            chain = [
                f"[{next_input_idx}:a]atrim=duration={dur:.6f}",
                "asetpts=PTS-STARTPTS",
                "aformat=sample_rates=48000:channel_layouts=stereo",
                f"volume={aclip.volume:.4f}",
            ]
        if aclip.fade_in > 0:
            chain.append(f"afade=t=in:st=0:d={min(aclip.fade_in, eff_dur):.6f}")
        if aclip.fade_out > 0:
            st_out = max(0.0, eff_dur - aclip.fade_out)
            chain.append(f"afade=t=out:st={st_out:.6f}:d={min(aclip.fade_out, eff_dur):.6f}")
        if aclip.start_at > 0:
            delay_ms = int(round(aclip.start_at * 1000))
            chain.append(f"adelay={delay_ms}|{delay_ms}")

        label = f"[aux{aux_idx}]"
        filter_parts.append(",".join(chain) + label)
        aux_labels.append(label)
        next_input_idx += 1

    if aux_labels:
        inputs_str = base_a + "".join(aux_labels)
        total_inputs = 1 + len(aux_labels)
        filter_parts.append(
            f"{inputs_str}amix=inputs={total_inputs}:duration=first:dropout_transition=0:normalize=0,"
            f"atrim=duration={total_duration:.6f}[aout]"
        )
        final_a = "[aout]"
    else:
        final_a = base_a

    filter_complex = ";".join(filter_parts)
    profile = QUALITY_PROFILES[quality]

    return [
        str(binary),
        "-hide_banner",
        "-y",
        *input_args,
        "-filter_complex",
        filter_complex,
        "-map",
        final_v,
        "-map",
        final_a,
        "-c:v",
        "libx264",
        "-preset",
        profile.preset,
        "-crf",
        str(profile.crf),
        "-pix_fmt",
        "yuv420p",
        "-c:a",
        "aac",
        "-b:a",
        profile.audio_bitrate,
        "-movflags",
        "+faststart",
        str(resolved_output),
    ]
