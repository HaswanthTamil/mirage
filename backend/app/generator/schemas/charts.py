"""Input schema for chart reasoning challenges."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from ._parsing import parse_number_list, parse_string_list
from .common import validate_color

ChartType = Literal["bar", "line", "pie", "scatter", "histogram"]


class ChartVisualData(BaseModel):
    """User-supplied chart specification.

    Two equivalent series forms are accepted:
    * ``data`` maps category labels to numbers (PRD form).
    * ``categories`` and ``values`` are parallel lists (or comma separated
      strings, which is what the Challenge Studio form sends).
    """

    model_config = ConfigDict(extra="forbid")

    chart_type: ChartType
    title: str = ""
    x_label: str = ""
    y_label: str = ""
    data: dict[str, float] | None = None
    categories: list[str] | str | None = None
    values: list[float] | str | None = None
    colors: list[str] | str | None = None

    @model_validator(mode="after")
    def _resolve_series(self) -> "ChartVisualData":
        if self.data is not None:
            if self.categories is not None or self.values is not None:
                raise ValueError(
                    "provide either 'data' or 'categories'/'values', not both"
                )
            if not self.data:
                raise ValueError("data must contain at least one category")
            categories = list(self.data.keys())
            values = [float(value) for value in self.data.values()]
        else:
            if self.categories is None or self.values is None:
                raise ValueError(
                    "chart requires 'data' or both 'categories' and 'values'"
                )
            categories = parse_string_list(self.categories, "categories")
            values = parse_number_list(self.values, "values")

        if len(categories) != len(values):
            raise ValueError(
                "categories and values must have the same number of entries"
            )
        if len(categories) > 16:
            raise ValueError("charts support at most 16 categories")
        if any(not label.strip() for label in categories):
            raise ValueError("category labels must not be empty")

        if self.chart_type == "pie":
            if any(value < 0 for value in values):
                raise ValueError("pie chart values must be non-negative")
            if sum(values) <= 0:
                raise ValueError("pie chart values must sum to a positive number")

        colors = (
            parse_string_list(self.colors, "colors") if self.colors is not None else []
        )
        for index, color in enumerate(colors):
            colors[index] = validate_color(color, field=f"colors[{index}]")

        self.categories = categories
        self.values = values
        self.colors = colors or None
        self.data = dict(zip(categories, values))
        return self

    @property
    def series(self) -> list[tuple[str, float]]:
        assert isinstance(self.categories, list)
        assert isinstance(self.values, list)
        return list(zip(self.categories, self.values))
