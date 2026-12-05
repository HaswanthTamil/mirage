"""Domain registry mapping identifiers to schemas and renderers."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from pydantic import BaseModel

from ..core.errors import UnsupportedDomainError
from ..renderers.base import Renderer
from ..renderers.charts import ChartRenderer
from ..renderers.objects import ObjectRenderer
from ..renderers.ocr import OcrRenderer
from ..renderers.patterns import PatternRenderer
from ..renderers.spatial import SpatialRenderer
from ..schemas.charts import ChartVisualData
from ..schemas.objects import ObjectVisualData
from ..schemas.ocr import OcrVisualData
from ..schemas.patterns import PatternVisualData
from ..schemas.spatial import SpatialVisualData

RENDERER_VERSION = "1.0.0"


@dataclass(frozen=True)
class DomainRegistration:
    id: str
    name: str
    description: str
    schema: type[BaseModel]
    renderer: Renderer
    renderer_version: str = RENDERER_VERSION


_REGISTRY: dict[str, DomainRegistration] = {}


def register(registration: DomainRegistration) -> None:
    if registration.id in _REGISTRY:
        raise ValueError(f"Domain {registration.id!r} is already registered")
    _REGISTRY[registration.id] = registration


def get_domain(domain: str) -> DomainRegistration:
    try:
        return _REGISTRY[domain]
    except KeyError as exc:
        raise UnsupportedDomainError() from exc


def list_domains() -> list[DomainRegistration]:
    return list(_REGISTRY.values())


def domain_ids() -> tuple[str, ...]:
    return tuple(_REGISTRY.keys())


def input_json_schema(domain: str) -> dict[str, Any]:
    registration = get_domain(domain)
    return registration.schema.model_json_schema()


def _register_defaults() -> None:
    register(
        DomainRegistration(
            id="chart_reasoning",
            name="Chart reasoning",
            description=(
                "Render user-supplied bar, line, pie, scatter, and histogram charts."
            ),
            schema=ChartVisualData,
            renderer=ChartRenderer(),
        )
    )
    register(
        DomainRegistration(
            id="ocr",
            name="OCR",
            description=(
                "Render text with configurable font, rotation, spacing, noise, blur, "
                "and contrast."
            ),
            schema=OcrVisualData,
            renderer=OcrRenderer(),
        )
    )
    register(
        DomainRegistration(
            id="object_recognition",
            name="Object recognition",
            description=(
                "Render procedural scenes containing user-specified geometric objects."
            ),
            schema=ObjectVisualData,
            renderer=ObjectRenderer(),
        )
    )
    register(
        DomainRegistration(
            id="spatial_reasoning",
            name="Spatial reasoning",
            description=(
                "Render objects with coordinates, containment, overlap, and orientation."
            ),
            schema=SpatialVisualData,
            renderer=SpatialRenderer(),
        )
    )
    register(
        DomainRegistration(
            id="pattern_recognition",
            name="Pattern recognition",
            description=(
                "Render repeating sequences, color and rotation patterns, grids, and "
                "missing-element puzzles."
            ),
            schema=PatternVisualData,
            renderer=PatternRenderer(),
        )
    )


_register_defaults()
