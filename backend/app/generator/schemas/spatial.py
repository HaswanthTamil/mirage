"""Input schema for spatial reasoning scenes."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from .common import validate_color
from .objects import SceneObject, parse_scene_objects

Containment = Literal["inside", "outside", "none"]
Overlap = Literal["none", "partial", "full"]
Orientation = Literal["upright", "rotated left", "rotated right"]


class SpatialVisualData(BaseModel):
    """Objects with coordinates, containment, overlap, and orientation."""

    model_config = ConfigDict(extra="forbid")

    objects: list[SceneObject | str] | str = Field(
        default="circle, triangle, square"
    )
    relationship: str = Field(default="", max_length=200)
    containment: Containment = "inside"
    overlap: Overlap = "none"
    orientation: Orientation = "upright"
    background: str = "#FFFFFF"
    size: int = Field(default=120, ge=8, le=600)
    seed: int = Field(default=0, ge=0)

    @field_validator("background")
    @classmethod
    def _validate_background(cls, value: str) -> str:
        return validate_color(value, field="background")

    @model_validator(mode="after")
    def _normalize_objects(self) -> "SpatialVisualData":
        self.objects = parse_scene_objects(
            self.objects,
            default_size=self.size,
            default_rotation=0,
            default_color=None,
            field="objects",
        )
        assert isinstance(self.objects, list)
        return self

    @property
    def scene_objects(self) -> list[SceneObject]:
        assert isinstance(self.objects, list)
        return self.objects
