"""Renderer implementations, one per supported visual domain."""

from __future__ import annotations

from .base import Renderer
from .charts import ChartRenderer
from .objects import ObjectRenderer
from .ocr import OcrRenderer
from .patterns import PatternRenderer
from .spatial import SpatialRenderer

__all__ = [
    "ChartRenderer",
    "ObjectRenderer",
    "OcrRenderer",
    "PatternRenderer",
    "Renderer",
    "SpatialRenderer",
]
