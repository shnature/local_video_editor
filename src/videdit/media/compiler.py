"""Compilador de Project a comando FFmpeg con filter_complex normalizado."""

from pathlib import Path

from videdit.core.storage import resolve_media_path
from videdit.exceptions import RenderError
from videdit.media.binaries import find_binary
from videdit.models.presets import (
    QUALITY_PROFILES,
    FitMode,
    MediaType,
    RenderQuality,
)
from videdit.models.project import Project


def _video_filter_for_clip(
    idx: int,
    duration: float,
    width: int,
    height: int,
    fps: int,
    fit_mode: FitMode,
    background_color: str,
) -> str:
    base = f"[{idx}:v]trim=duration={duration:.6f},setpts=PTS-STARTPTS"
    norm = f"setsar=1,fps={fps},format=yuv420p[v{idx}]"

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
) -> str:
    if has_active_audio:
        return (
            f"[{idx}:a]atrim=duration={duration:.6f},asetpts=PTS-STARTPTS,"
            f"aformat=sample_rates=48000:channel_layouts=stereo,"
            f"volume={volume:.4f},"
            f"apad=whole_dur={duration:.6f},atrim=duration={duration:.6f}[a{idx}]"
        )
    return f"anullsrc=r=48000:cl=stereo:d={duration:.6f}[a{idx}]"


def build_render_command(
    project: Project,
    project_path: Path,
    output_path: Path,
    quality: RenderQuality = RenderQuality.STANDARD,
    ffmpeg_bin: Path | None = None,
) -> list[str]:
    """Compila el proyecto en una lista de argumentos segura para ejecutar FFmpeg."""
    if not project.video_track:
        raise RenderError("No se puede renderizar un proyecto vacío (video_track no tiene clips).")

    binary = ffmpeg_bin or find_binary("ffmpeg")
    resolved_output = Path(output_path).resolve()

    input_args: list[str] = []
    filter_parts: list[str] = []
    concat_inputs: list[str] = []

    width = project.settings.width
    height = project.settings.height
    fps = project.settings.fps
    bg_color = project.settings.background_color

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
        if resolved_input == resolved_output:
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
            )
        )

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
            )
        )
        concat_inputs.append(f"[v{idx}][a{idx}]")

    n_clips = len(project.video_track)
    filter_parts.append(f"{''.join(concat_inputs)}concat=n={n_clips}:v=1:a=1[vout][aout]")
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
        "[vout]",
        "-map",
        "[aout]",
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
