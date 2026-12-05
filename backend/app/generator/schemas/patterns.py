"""Input schema for pattern recognition sequences and grids."""

from __future__ import annotations

import math
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from ._parsing import parse_degrees, parse_string_list, split_csv
from .common import validate_color
from .objects import shape_from_name

PatternType = Literal[
    "alternating shapes",
    "alternating colors",
    "rotation",
    "symmetry",
    "grid",
    "sequence",
]
Symmetry = Literal["none", "horizontal", "vertical", "radial"]


def _parse_grid(value: object) -> tuple[int, int]:
    if isinstance(value, str):
        cleaned = (
            value.lower()
            .replace("×", "x")
            .replace("*", "x")
            .replace(" by ", "x")
            .strip()
        )
        parts = [part for part in cleaned.replace(",", "x").split("x") if part.strip()]
        if len(parts) != 2:
            raise ValueError("grid must look like '2 x 3'")
        try:
            rows, cols = (int(part.strip()) for part in parts)
        except ValueError as exc:
            raise ValueError("grid rows and columns must be integers") from exc
    elif isinstance(value, (list, tuple)) and len(value) == 2:
        try:
            rows, cols = (int(item) for item in value)
        except (TypeError, ValueError) as exc:
            raise ValueError("grid rows and columns must be integers") from exc
    else:
        raise ValueError("grid must be a string like '2 x 3' or a pair of integers")
    if not (1 <= rows <= 8 and 1 <= cols <= 8):
        raise ValueError("grid dimensions must be between 1 and 8")
    if rows * cols > 36:
        raise ValueError("grids support at most 36 cells")
    return rows, cols


class PatternVisualData(BaseModel):
    """A user-authored repeating pattern or missing-cell puzzle."""

    model_config = ConfigDict(extra="forbid")

    pattern_type: PatternType = "alternating shapes"
    sequence: list[str] | str = "Circle, Square, Circle, ?"
    grid: str | list[int] | tuple[int, int] = "2 × 3"
    missing_element: str | None = "last position"
    symmetry: Symmetry = "none"
    rotation: str | float = 0
    colors: list[str] | str | None = None
    background: str = "#FFFFFF"
    seed: int = Field(default=0, ge=0)

    @field_validator("background")
    @classmethod
    def _validate_background(cls, value: str) -> str:
        return validate_color(value, field="background")

    @model_validator(mode="after")
    def _normalize_pattern(self) -> "PatternVisualData":
        raw_sequence = (
            split_csv(self.sequence)
            if isinstance(self.sequence, str)
            else [str(item).strip() for item in self.sequence if str(item).strip()]
        )
        if not raw_sequence:
            raise ValueError("sequence must contain at least one element")

        sequence: list[str] = []
        for item in raw_sequence:
            lowered = item.strip().lower()
            if lowered in {"?", "missing", "blank", "none"}:
                sequence.append("?")
                continue
            shape, _ = shape_from_name(lowered)
            sequence.append(shape)

        rows, cols = _parse_grid(self.grid)
        if len(sequence) > rows * cols:
            raise ValueError(
                f"sequence has {len(sequence)} elements but the grid only has "
                f"{rows * cols} cells"
            )

        marker = (self.missing_element or "").strip().lower()
        if "?" not in sequence and marker not in {"", "none"}:
            if marker.startswith("last"):
                sequence[-1] = "?"
            elif marker.startswith("first"):
                sequence[0] = "?"
            elif marker.startswith("index"):
                try:
                    index = int(marker.split()[-1])
                except ValueError as exc:
                    raise ValueError(
                        "missing_element index must be an integer"
                    ) from exc
                if not 0 <= index < len(sequence):
                    raise ValueError("missing_element index is outside the sequence")
                sequence[index] = "?"
            else:
                # A free-form missing-element label still marks a missing cell.
                sequence[-1] = "?"

        rotation = parse_degrees(self.rotation, field="rotation")
        if not math.isfinite(rotation):
            raise ValueError("rotation must be finite")

        colors: list[str] = []
        if self.colors is not None:
            colors = parse_string_list(self.colors, "colors")
            for index, color in enumerate(colors):
                colors[index] = validate_color(color, field=f"colors[{index}]")

        self.sequence = sequence
        self.grid = [rows, cols]
        self.rotation = rotation
        self.colors = colors or None
        return self

    @property
    def cells(self) -> tuple[int, int]:
        assert isinstance(self.grid, list)
        return int(self.grid[0]), int(self.grid[1])

    @property
    def elements(self) -> list[str]:
        assert isinstance(self.sequence, list)
        return self.sequence

    @property
    def rotation_degrees(self) -> float:
        return float(self.rotation)
