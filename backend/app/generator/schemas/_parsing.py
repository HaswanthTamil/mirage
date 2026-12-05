"""Small parsing helpers shared by domain input schemas."""

from __future__ import annotations

import math
from typing import Any

Number = int | float


def split_csv(value: str) -> list[str]:
    return [part.strip() for part in value.replace("\n", ",").split(",") if part.strip()]


def parse_string_list(value: str | list[str] | None, field: str) -> list[str]:
    if value is None:
        return []
    if isinstance(value, str):
        items = split_csv(value)
    else:
        items = [str(item).strip() for item in value if str(item).strip()]
    if not items:
        raise ValueError(f"{field} must contain at least one value")
    return items


def parse_number(value: Any, field: str) -> float:
    try:
        number = float(value)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"{field} values must be numeric") from exc
    if not math.isfinite(number):
        raise ValueError(f"{field} values must be finite numbers")
    return number


def parse_number_list(
    value: str | list[Number] | tuple[Number, ...] | None,
    field: str,
) -> list[float]:
    if value is None:
        return []
    if isinstance(value, str):
        raw = split_csv(value)
    elif isinstance(value, (list, tuple)):
        raw = list(value)
    else:
        raw = [value]
    if not raw:
        raise ValueError(f"{field} must contain at least one value")
    return [parse_number(item, field) for item in raw]


def parse_degrees(value: str | float | int | None, field: str = "rotation") -> float:
    if value is None:
        return 0.0
    if isinstance(value, str):
        cleaned = value.strip().replace("°", "").replace("deg", "").strip()
        if not cleaned:
            return 0.0
        try:
            return float(cleaned)
        except ValueError as exc:
            raise ValueError(f"{field} must be a number of degrees") from exc
    try:
        return float(value)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"{field} must be a number of degrees") from exc
