"""Esquemas Pydantic v2 para project.json (retrocompatibles con Fase 1)."""

import re

from pydantic import BaseModel, Field, field_validator, model_validator

from videdit.models.presets import (
    ALLOWED_FPS,
    DEFAULT_FONT,
    DEFAULT_TRANSITION_DURATION,
    MAX_TRANSITION_DURATION,
    MIN_TRANSITION_DURATION,
    PRESET_DIMENSIONS,
    AudioTrackKind,
    FitMode,
    ImagePosition,
    MediaType,
    ProjectPreset,
    SubtitleStylePreset,
    TextPosition,
    TransitionType,
)

_HEX_COLOR_RE = re.compile(r"^#[0-9A-Fa-f]{6}([0-9A-Fa-f]{2})?$")


def _validate_hex_color(value: str, field_name: str) -> str:
    if not _HEX_COLOR_RE.match(value):
        raise ValueError(
            f"Color inválido en '{field_name}' ({value}). Usa formato hexadecimal #RRGGBB o #RRGGBBAA."
        )
    return value.upper()


class ProjectSettings(BaseModel):
    preset: ProjectPreset = ProjectPreset.YOUTUBE_1080P
    width: int = Field(default=1920, gt=0)
    height: int = Field(default=1080, gt=0)
    fps: int = Field(default=30)
    background_color: str = Field(default="#000000")

    @field_validator("fps")
    @classmethod
    def validate_fps(cls, value: int) -> int:
        if value not in ALLOWED_FPS:
            allowed = ", ".join(str(v) for v in ALLOWED_FPS)
            raise ValueError(f"FPS no soportado ({value}). Valores permitidos: {allowed}.")
        return value

    @classmethod
    def from_preset(cls, preset: ProjectPreset, fps: int = 30) -> "ProjectSettings":
        width, height = PRESET_DIMENSIONS[preset]
        return cls(preset=preset, width=width, height=height, fps=fps)


class MediaAsset(BaseModel):
    path: str
    type: MediaType
    duration: float | None = Field(default=None, ge=0.0)
    width: int | None = Field(default=None, gt=0)
    height: int | None = Field(default=None, gt=0)
    fps: float | None = Field(default=None, gt=0.0)
    has_audio: bool = False
    rotation: int = 0


class Transition(BaseModel):
    type: TransitionType = TransitionType.CROSSFADE
    duration: float = Field(
        default=DEFAULT_TRANSITION_DURATION,
        ge=MIN_TRANSITION_DURATION,
        le=MAX_TRANSITION_DURATION,
    )


class VideoClip(BaseModel):
    id: str = Field(min_length=1)
    media_id: str = Field(min_length=1)
    source_in: float = Field(default=0.0, ge=0.0)
    source_out: float = Field(gt=0.0)
    fit_mode: FitMode = FitMode.COVER
    volume: float = Field(default=1.0, ge=0.0, le=2.0)
    muted: bool = False
    fade_in: float = Field(default=0.0, ge=0.0)
    fade_out: float = Field(default=0.0, ge=0.0)
    transition_out: Transition | None = None

    @model_validator(mode="after")
    def validate_source_and_fades(self) -> "VideoClip":
        if self.source_out <= self.source_in:
            raise ValueError(
                f"Rango de clip inválido: source_out ({self.source_out}) debe ser mayor que source_in ({self.source_in})."
            )
        if self.fade_in + self.fade_out > self.duration + 1e-6:
            raise ValueError(
                f"Los fades ({self.fade_in}s + {self.fade_out}s) superan la duración del clip ({self.duration:.3f}s)."
            )
        return self

    @property
    def duration(self) -> float:
        return round(self.source_out - self.source_in, 6)


class AudioClip(BaseModel):
    id: str = Field(min_length=1)
    media_id: str = Field(min_length=1)
    track: AudioTrackKind = AudioTrackKind.AUDIO
    start_at: float = Field(default=0.0, ge=0.0)
    source_in: float = Field(default=0.0, ge=0.0)
    source_out: float = Field(gt=0.0)
    volume: float = Field(default=0.2, ge=0.0, le=2.0)
    muted: bool = False
    loop: bool = False
    fade_in: float = Field(default=0.0, ge=0.0)
    fade_out: float = Field(default=0.0, ge=0.0)

    @model_validator(mode="after")
    def validate_audio_range(self) -> "AudioClip":
        if self.source_out <= self.source_in:
            raise ValueError(
                f"Rango de audio inválido: source_out ({self.source_out}) debe ser mayor que source_in ({self.source_in})."
            )
        if self.fade_in + self.fade_out > self.duration + 1e-6:
            raise ValueError(
                f"Los fades de audio ({self.fade_in}s + {self.fade_out}s) superan la duración del clip ({self.duration:.3f}s)."
            )
        return self

    @property
    def duration(self) -> float:
        return round(self.source_out - self.source_in, 6)


class TextStyle(BaseModel):
    font: str = Field(default=DEFAULT_FONT, min_length=1)
    size: int | None = Field(default=None, gt=0)
    color: str = Field(default="#FFFFFF")
    outline_color: str = Field(default="#000000")
    outline_width: float = Field(default=3.0, ge=0.0, le=20.0)
    bg_color: str | None = Field(default=None)
    bold: bool = True

    @field_validator("color")
    @classmethod
    def validate_color(cls, value: str) -> str:
        return _validate_hex_color(value, "color")

    @field_validator("outline_color")
    @classmethod
    def validate_outline_color(cls, value: str) -> str:
        return _validate_hex_color(value, "outline_color")

    @field_validator("bg_color")
    @classmethod
    def validate_bg_color(cls, value: str | None) -> str | None:
        if value is None:
            return None
        return _validate_hex_color(value, "bg_color")


class TextOverlay(BaseModel):
    id: str = Field(min_length=1)
    text: str = Field(min_length=1)
    start: float = Field(ge=0.0)
    end: float = Field(gt=0.0)
    position: TextPosition = TextPosition.TOP_SAFE
    x: float | None = Field(default=None, ge=0.0, le=1.0)
    y: float | None = Field(default=None, ge=0.0, le=1.0)
    style: TextStyle = Field(default_factory=TextStyle)

    @model_validator(mode="after")
    def validate_text_overlay(self) -> "TextOverlay":
        if not self.text.strip():
            raise ValueError("El texto en pantalla no puede estar vacío.")
        if self.end <= self.start:
            raise ValueError(
                f"Rango de texto inválido: end ({self.end}) debe ser mayor que start ({self.start})."
            )
        if self.position == TextPosition.CUSTOM:
            if self.x is None or self.y is None:
                raise ValueError("La posición 'custom' requiere coordenadas 'x' e 'y' entre 0.0 y 1.0.")
        elif self.x is not None or self.y is not None:
            if self.x is None or self.y is None:
                raise ValueError("Si indicas coordenadas personalizadas, debes proporcionar tanto 'x' como 'y'.")
            self.position = TextPosition.CUSTOM
        return self


class SubtitleItem(BaseModel):
    id: str = Field(min_length=1)
    start: float = Field(ge=0.0)
    end: float = Field(gt=0.0)
    text: str = Field(min_length=1)

    @model_validator(mode="after")
    def validate_subtitle(self) -> "SubtitleItem":
        if not self.text.strip():
            raise ValueError("El texto del subtítulo no puede estar vacío.")
        if self.end <= self.start:
            raise ValueError(
                f"Rango de subtítulo inválido: end ({self.end}) debe ser mayor que start ({self.start})."
            )
        return self


class ImageOverlay(BaseModel):
    id: str = Field(min_length=1)
    media_id: str = Field(min_length=1)
    start: float = Field(ge=0.0)
    end: float = Field(gt=0.0)
    position: ImagePosition = ImagePosition.CENTER
    x: float | None = Field(default=None, ge=0.0, le=1.0)
    y: float | None = Field(default=None, ge=0.0, le=1.0)
    scale: float = Field(default=0.35, gt=0.05, le=1.0)
    opacity: float = Field(default=1.0, ge=0.0, le=1.0)

    @model_validator(mode="after")
    def validate_image_overlay(self) -> "ImageOverlay":
        if self.end <= self.start:
            raise ValueError(
                f"Rango de imagen inválido: end ({self.end}) debe ser mayor que start ({self.start})."
            )
        if self.position == ImagePosition.CUSTOM:
            if self.x is None or self.y is None:
                raise ValueError(
                    "La posición 'custom' requiere coordenadas 'x' e 'y' entre 0.0 y 1.0."
                )
        elif self.x is not None or self.y is not None:
            if self.x is None or self.y is None:
                raise ValueError(
                    "Si indicas coordenadas personalizadas, debes proporcionar tanto 'x' como 'y'."
                )
            self.position = ImagePosition.CUSTOM
        return self


class SubtitlesConfig(BaseModel):
    style_preset: SubtitleStylePreset = SubtitleStylePreset.YOUTUBE_CLASSIC
    burn_in: bool = True
    font: str | None = None
    position: TextPosition = TextPosition.BOTTOM_SAFE
    x: float | None = Field(default=None, ge=0.0, le=1.0)
    y: float | None = Field(default=None, ge=0.0, le=1.0)
    items: list[SubtitleItem] = Field(default_factory=list)

    @model_validator(mode="after")
    def validate_subtitles_position(self) -> "SubtitlesConfig":
        if self.position == TextPosition.CUSTOM:
            if self.x is None or self.y is None:
                raise ValueError(
                    "La posición 'custom' de subtítulos requiere coordenadas 'x' e 'y' entre 0.0 y 1.0."
                )
        elif self.x is not None or self.y is not None:
            if self.x is None or self.y is None:
                raise ValueError(
                    "Si indicas coordenadas personalizadas de subtítulos, debes proporcionar tanto 'x' como 'y'."
                )
            self.position = TextPosition.CUSTOM
        return self


class Project(BaseModel):
    version: str = "1.0"
    name: str = Field(min_length=1)
    settings: ProjectSettings = Field(default_factory=ProjectSettings)
    media: dict[str, MediaAsset] = Field(default_factory=dict)
    video_track: list[VideoClip] = Field(default_factory=list)
    audio_track: list[AudioClip] = Field(default_factory=list)
    image_track: list[ImageOverlay] = Field(default_factory=list)
    text_track: list[TextOverlay] = Field(default_factory=list)
    subtitles: SubtitlesConfig = Field(default_factory=SubtitlesConfig)
