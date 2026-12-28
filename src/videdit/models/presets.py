"""Presets de proyecto, modos de encuadre, transiciones, textos, subtítulos y perfiles de calidad."""

from dataclasses import dataclass
from enum import Enum
from pathlib import Path


class ProjectPreset(str, Enum):
    YOUTUBE_1080P = "youtube_1080p"
    INSTAGRAM_REELS = "instagram_reels"


class FitMode(str, Enum):
    COVER = "cover"
    FIT = "fit"
    BLUR_BG = "blur_bg"


class RenderQuality(str, Enum):
    DRAFT = "draft"
    STANDARD = "standard"
    HIGH = "high"


class MediaType(str, Enum):
    VIDEO = "video"
    IMAGE = "image"
    AUDIO = "audio"


class TransitionType(str, Enum):
    CROSSFADE = "crossfade"
    FADE_BLACK = "fade_black"
    SLIDE_LEFT = "slide_left"
    SLIDE_RIGHT = "slide_right"
    WIPE_LEFT = "wipe_left"
    WIPE_RIGHT = "wipe_right"


class TextPosition(str, Enum):
    TOP_SAFE = "top_safe"
    CENTER = "center"
    BOTTOM_SAFE = "bottom_safe"
    LOWER_THIRD = "lower_third"
    CUSTOM = "custom"


class SubtitleStylePreset(str, Enum):
    YOUTUBE_CLASSIC = "youtube_classic"
    REELS_BOLD = "reels_bold"


class AudioTrackKind(str, Enum):
    AUDIO = "audio"
    MUSIC = "music"


class ImagePosition(str, Enum):
    TOP_SAFE = "top_safe"
    CENTER = "center"
    BOTTOM_SAFE = "bottom_safe"
    TOP_LEFT = "top_left"
    TOP_RIGHT = "top_right"
    BOTTOM_LEFT = "bottom_left"
    BOTTOM_RIGHT = "bottom_right"
    CUSTOM = "custom"


@dataclass(frozen=True)
class QualityProfile:
    preset: str
    crf: int
    audio_bitrate: str


PRESET_DIMENSIONS: dict[ProjectPreset, tuple[int, int]] = {
    ProjectPreset.YOUTUBE_1080P: (1920, 1080),
    ProjectPreset.INSTAGRAM_REELS: (1080, 1920),
}

QUALITY_PROFILES: dict[RenderQuality, QualityProfile] = {
    RenderQuality.DRAFT: QualityProfile(preset="ultrafast", crf=28, audio_bitrate="128k"),
    RenderQuality.STANDARD: QualityProfile(preset="medium", crf=20, audio_bitrate="192k"),
    RenderQuality.HIGH: QualityProfile(preset="slow", crf=16, audio_bitrate="256k"),
}

XFADE_MAP: dict[TransitionType, str] = {
    TransitionType.CROSSFADE: "fade",
    TransitionType.FADE_BLACK: "fadeblack",
    TransitionType.SLIDE_LEFT: "slideleft",
    TransitionType.SLIDE_RIGHT: "slideright",
    TransitionType.WIPE_LEFT: "wipeleft",
    TransitionType.WIPE_RIGHT: "wiperight",
}

SUPPORTED_EXTENSIONS: dict[str, MediaType] = {
    ".mp4": MediaType.VIDEO,
    ".mov": MediaType.VIDEO,
    ".mkv": MediaType.VIDEO,
    ".webm": MediaType.VIDEO,
    ".png": MediaType.IMAGE,
    ".jpg": MediaType.IMAGE,
    ".jpeg": MediaType.IMAGE,
    ".webp": MediaType.IMAGE,
    ".mp3": MediaType.AUDIO,
    ".wav": MediaType.AUDIO,
    ".m4a": MediaType.AUDIO,
    ".aac": MediaType.AUDIO,
    ".ogg": MediaType.AUDIO,
    ".flac": MediaType.AUDIO,
}

ALLOWED_FPS: tuple[int, ...] = (30, 60)
DEFAULT_IMAGE_DURATION: float = 3.0
DEFAULT_TRANSITION_DURATION: float = 0.4
MIN_TRANSITION_DURATION: float = 0.1
MAX_TRANSITION_DURATION: float = 2.0
DEFAULT_FONT: str = "Segoe UI"


def detect_media_type_from_extension(path: Path) -> MediaType | None:
    """Devuelve el tipo de media según la extensión del archivo, o None si no está soportada."""
    return SUPPORTED_EXTENSIONS.get(path.suffix.lower())
