"""Esquemas Pydantic v2 para project.json."""

from typing import Any

from pydantic import BaseModel, Field, field_validator, model_validator

from videdit.models.presets import (
    ALLOWED_FPS,
    PRESET_DIMENSIONS,
    FitMode,
    MediaType,
    ProjectPreset,
)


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


class VideoClip(BaseModel):
    id: str = Field(min_length=1)
    media_id: str = Field(min_length=1)
    source_in: float = Field(default=0.0, ge=0.0)
    source_out: float = Field(gt=0.0)
    fit_mode: FitMode = FitMode.COVER
    volume: float = Field(default=1.0, ge=0.0, le=2.0)
    muted: bool = False
    # Reservado para compatibilidad con Fase 2 (transiciones)
    transition_out: dict[str, Any] | None = None

    @model_validator(mode="after")
    def validate_source_range(self) -> "VideoClip":
        if self.source_out <= self.source_in:
            raise ValueError(
                f"Rango de clip inválido: source_out ({self.source_out}) debe ser mayor que source_in ({self.source_in})."
            )
        return self

    @property
    def duration(self) -> float:
        return round(self.source_out - self.source_in, 6)


class SubtitlesConfig(BaseModel):
    style_preset: str = "youtube_classic"
    burn_in: bool = True
    items: list[dict[str, Any]] = Field(default_factory=list)


class Project(BaseModel):
    version: str = "1.0"
    name: str = Field(min_length=1)
    settings: ProjectSettings = Field(default_factory=ProjectSettings)
    media: dict[str, MediaAsset] = Field(default_factory=dict)
    video_track: list[VideoClip] = Field(default_factory=list)
    audio_track: list[dict[str, Any]] = Field(default_factory=list)
    text_track: list[dict[str, Any]] = Field(default_factory=list)
    subtitles: SubtitlesConfig = Field(default_factory=SubtitlesConfig)
