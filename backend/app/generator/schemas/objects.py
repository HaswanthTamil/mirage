"""Input schemas for procedural object recognition scenes."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from ._parsing import split_csv
from .common import validate_color

ShapeName = Literal[
    "circle",
    "ellipse",
    "square",
    "rectangle",
    "triangle",
    "diamond",
    "polygon",
]
Placement = Literal[
    "left to right",
    "left_to_right",
    "scattered",
    "clustered",
    "grid",
    "overlap",
]

_SHAPE_ALIASES: dict[str, tuple[str, int | None]] = {
    "circle": ("circle", None),
    "round": ("circle", None),
    "ellipse": ("ellipse", None),
    "oval": ("ellipse", None),
    "square": ("square", None),
    "rectangle": ("rectangle", None),
    "rect": ("rectangle", None),
    "box": ("rectangle", None),
    "triangle": ("triangle", None),
    "diamond": ("diamond", None),
    "rhombus": ("diamond", None),
    "polygon": ("polygon", 5),
    "pentagon": ("polygon", 5),
    "hexagon": ("polygon", 6),
    "heptagon": ("polygon", 7),
    "octagon": ("polygon", 8),
}

SHAPE_NAMES: frozenset[str] = frozenset(_SHAPE_ALIASES)


def shape_from_name(value: str) -> tuple[str, int | None]:
    key = value.strip().lower()
    if key not in _SHAPE_ALIASES:
        raise ValueError(
            f"unsupported shape {value!r}; use one of "
            f"{', '.join(sorted(SHAPE_NAMES))}"
        )
    return _SHAPE_ALIASES[key]


class SceneObject(BaseModel):
    """One geometric object in a rendered scene.

    Coordinates are normalized (0-1) when <= 1, otherwise treated as pixels.
    """

    model_config = ConfigDict(extra="forbid")

    shape: ShapeName = "circle"
    color: str | None = None
    size: int = Field(default=92, ge=8, le=900)
    width: int | None = Field(default=None, ge=1, le=1024)
    height: int | None = Field(default=None, ge=1, le=1024)
    x: float | None = Field(default=None, ge=0, le=1024)
    y: float | None = Field(default=None, ge=0, le=1024)
    rotation: float = Field(default=0, ge=-180, le=180)
    sides: int = Field(default=5, ge=3, le=12)
    opacity: float = Field(default=1.0, ge=0, le=1)

    @field_validator("color")
    @classmethod
    def _validate_color(cls, value: str | None) -> str | None:
        if value is None:
            return None
        return validate_color(value)


def parse_scene_objects(
    raw: Any,
    *,
    default_size: int,
    default_rotation: float,
    default_color: str | None,
    field: str = "objects",
) -> list[SceneObject]:
    """Normalize string shorthands and object dictionaries to SceneObject list."""

    objects: list[SceneObject] = []
    if isinstance(raw, str):
        names = split_csv(raw)
        if not names:
            raise ValueError(f"{field} must contain at least one shape")
        if len(names) > 12:
            raise ValueError(f"{field} supports at most 12 objects")
        for name in names:
            shape, sides = shape_from_name(name)
            objects.append(
                SceneObject(
                    shape=shape,  # type: ignore[arg-type]
                    color=default_color,
                    size=default_size,
                    rotation=default_rotation,
                    sides=sides or 5,
                )
            )
        return objects

    if isinstance(raw, list):
        if not raw:
            raise ValueError(f"{field} must contain at least one object")
        if len(raw) > 12:
            raise ValueError(f"{field} supports at most 12 objects")
        for index, item in enumerate(raw):
            if isinstance(item, str):
                shape, sides = shape_from_name(item)
                objects.append(
                    SceneObject(
                        shape=shape,  # type: ignore[arg-type]
                        color=default_color,
                        size=default_size,
                        rotation=default_rotation,
                        sides=sides or 5,
                    )
                )
                continue
            if isinstance(item, SceneObject):
                obj = item.model_copy(deep=True)
            elif isinstance(item, dict):
                obj = SceneObject.model_validate(item)
            else:
                raise ValueError(f"{field}[{index}] must be a shape name or object")
            provided = obj.model_fields_set
            if "size" not in provided:
                obj.size = default_size
            if "rotation" not in provided:
                obj.rotation = default_rotation
            if "color" not in provided:
                obj.color = default_color
            objects.append(obj)
        return objects

    raise ValueError(f"{field} must be a shape list or comma separated string")


class ObjectVisualData(BaseModel):
    """Procedural scene of recognized geometric objects."""

    model_config = ConfigDict(extra="forbid")

    objects: list[SceneObject | str] | str = Field(
        default="circle, square, triangle"
    )
    color: str = "oxide"
    position: Placement = "left to right"
    size: int = Field(default=92, ge=8, le=900)
    rotation: float = Field(default=0, ge=-180, le=180)
    overlap: bool = False
    background: str = "#FFFFFF"
    seed: int = Field(default=0, ge=0)

    @field_validator("color")
    @classmethod
    def _validate_color(cls, value: str) -> str:
        return validate_color(value)

    @field_validator("background")
    @classmethod
    def _validate_background(cls, value: str) -> str:
        return validate_color(value, field="background")

    @model_validator(mode="after")
    def _normalize_objects(self) -> "ObjectVisualData":
        self.objects = parse_scene_objects(
            self.objects,
            default_size=self.size,
            default_rotation=self.rotation,
            default_color=self.color,
            field="objects",
        )
        assert isinstance(self.objects, list)
        return self

    @property
    def scene_objects(self) -> list[SceneObject]:
        assert isinstance(self.objects, list)
        return self.objects
