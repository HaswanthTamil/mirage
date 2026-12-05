"""Common renderer interface."""

from __future__ import annotations

from typing import Any, Protocol

from PIL import Image
from pydantic import BaseModel


class Renderer(Protocol):
    """Render exactly one image from validated domain-specific data."""

    def render(self, visual_data: BaseModel | dict[str, Any]) -> Image.Image:
        ...
