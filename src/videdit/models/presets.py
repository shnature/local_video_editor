"""Presets de proyecto, modos de encuadre, perfiles de calidad y tipos de media."""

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
}

ALLOWED_FPS: tuple[int, ...] = (30, 60)
DEFAULT_IMAGE_DURATION: float = 3.0


def detect_media_type_from_extension(path: Path) -> MediaType | None:
    """Devuelve el tipo de media según la extensión del archivo, o None si no está soportada."""
    return SUPPORTED_EXTENSIONS.get(path.suffix.lower())
