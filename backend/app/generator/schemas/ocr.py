"""Input schema for OCR challenges."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from .common import validate_color

Alignment = Literal["left", "center", "right"]


class TextRegion(BaseModel):
    """One positioned text region inside an OCR scene."""

    model_config = ConfigDict(extra="forbid")

    text: str = Field(min_length=1)
    font_size: int = Field(default=44, ge=8, le=220)
    rotation: float = Field(default=0, ge=-180, le=180)
    alignment: Alignment = "center"
    spacing: int = Field(default=0, ge=0, le=100)
    x: float | None = Field(default=None, ge=0, le=1)
    y: float | None = Field(default=None, ge=0, le=1)

    @field_validator("text")
    @classmethod
    def _text_must_not_be_empty(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("region text must not be empty")
        return value


class OcrVisualData(BaseModel):
    """Text, typography, and degradation settings for an OCR scene."""

    model_config = ConfigDict(extra="forbid")

    text: str = ""
    font_family: str = Field(default="DejaVu Sans", min_length=1, max_length=80)
    font_size: int = Field(default=44, ge=8, le=220)
    rotation: float = Field(default=0, ge=-180, le=180)
    alignment: Alignment = "center"
    foreground: str = "#1f2933"
    background: str = "#FFFFFF"
    spacing: int = Field(default=0, ge=0, le=100)
    blur: float = Field(default=0, ge=0, le=20)
    noise: float = Field(default=0, ge=0, le=1)
    noise_level: float | None = Field(default=None, ge=0, le=10)
    distortion: float = Field(default=0, ge=0, le=20)
    low_contrast: bool = False
    regions: list[TextRegion] | None = Field(default=None, max_length=8)
    seed: int = Field(default=0, ge=0)

    @field_validator("foreground")
    @classmethod
    def _validate_foreground(cls, value: str) -> str:
        return validate_color(value, field="foreground")

    @field_validator("background")
    @classmethod
    def _validate_background(cls, value: str) -> str:
        return validate_color(value, field="background")

    @model_validator(mode="after")
    def _resolve_text_and_noise(self) -> "OcrVisualData":
        has_text = bool(self.text.strip())
        has_regions = bool(self.regions)
        if not has_text and not has_regions:
            raise ValueError("ocr requires non-empty 'text' or at least one region")

        if self.regions:
            for region in self.regions:
                if not region.text.strip():
                    raise ValueError("ocr regions must not contain empty text")

        # Challenge Studio exposes a 0-10 noise level; the canonical schema
        # uses a normalized 0-1 noise amount.
        if self.noise_level is not None:
            self.noise = self.noise_level / 10.0
        return self
