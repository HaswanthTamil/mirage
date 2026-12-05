"""Pillow-based procedural object recognition renderer."""

from __future__ import annotations

import math
import random

from PIL import Image

from ..schemas.objects import ObjectVisualData, SceneObject
from ._draw import draw_shape, palette_color, resolve_color, rgba

CANVAS_SIZE = 1024
BACKGROUND = "#FFFFFF"


class ObjectRenderer:
    """Render a deterministic scene of user-specified geometric objects."""

    def render(self, visual_data: ObjectVisualData) -> Image.Image:
        if isinstance(visual_data, dict):
            visual_data = ObjectVisualData.model_validate(visual_data)
        background = resolve_color(visual_data.background, BACKGROUND)
        canvas = Image.new("RGBA", (CANVAS_SIZE, CANVAS_SIZE), rgba(background))

        objects = visual_data.scene_objects
        positions = self._layout(visual_data, objects)

        for index, (obj, (center_x, center_y)) in enumerate(zip(objects, positions)):
            if obj.x is not None:
                center_x = self._coordinate(obj.x)
            if obj.y is not None:
                center_y = self._coordinate(obj.y)
            width, height = self._dimensions(obj)
            if obj.color and obj.color.strip().lower() != visual_data.color.strip().lower():
                color = resolve_color(obj.color)
            else:
                color = palette_color(visual_data.color, index)
            draw_shape(
                canvas,
                obj.shape,
                center_x,
                center_y,
                width,
                height,
                fill=color,
                rotation=obj.rotation,
                sides=obj.sides,
                opacity=obj.opacity,
            )
        return canvas

    def _coordinate(self, value: float) -> float:
        return value * CANVAS_SIZE if value <= 1 else value

    def _dimensions(self, obj: SceneObject) -> tuple[float, float]:
        base = float(obj.size)
        if obj.shape in {"rectangle"}:
            width = float(obj.width) if obj.width is not None else base * 1.45
            height = float(obj.height) if obj.height is not None else base * 0.82
        elif obj.shape in {"ellipse"}:
            width = float(obj.width) if obj.width is not None else base * 1.35
            height = float(obj.height) if obj.height is not None else base * 0.82
        else:
            width = float(obj.width) if obj.width is not None else base
            height = float(obj.height) if obj.height is not None else base
        return width, height

    def _layout(
        self,
        visual_data: ObjectVisualData,
        objects: list[SceneObject],
    ) -> list[tuple[float, float]]:
        count = len(objects)
        if count == 1:
            return [(CANVAS_SIZE / 2, CANVAS_SIZE / 2)]

        position = visual_data.position
        if position == "left_to_right":
            position = "left to right"

        if position == "left to right":
            span = 724 if not visual_data.overlap else 520
            left = (CANVAS_SIZE - span) / 2
            return [
                (left + index * span / (count - 1), CANVAS_SIZE / 2)
                for index in range(count)
            ]

        if position == "grid":
            columns = math.ceil(math.sqrt(count))
            rows = math.ceil(count / columns)
            cell_w = 720 / columns
            cell_h = 720 / rows
            origin_x = (CANVAS_SIZE - cell_w * columns) / 2
            origin_y = (CANVAS_SIZE - cell_h * rows) / 2
            return [
                (
                    origin_x + (index % columns + 0.5) * cell_w,
                    origin_y + (index // columns + 0.5) * cell_h,
                )
                for index in range(count)
            ]

        if position == "scattered":
            generator = random.Random(visual_data.seed)
            columns = math.ceil(math.sqrt(count))
            rows = math.ceil(count / columns)
            cell_w = 680 / columns
            cell_h = 620 / rows
            origin_x = (CANVAS_SIZE - cell_w * columns) / 2
            origin_y = (CANVAS_SIZE - cell_h * rows) / 2
            positions = []
            for index in range(count):
                jitter_x = generator.uniform(-cell_w * 0.22, cell_w * 0.22)
                jitter_y = generator.uniform(-cell_h * 0.22, cell_h * 0.22)
                positions.append(
                    (
                        origin_x + (index % columns + 0.5) * cell_w + jitter_x,
                        origin_y + (index // columns + 0.5) * cell_h + jitter_y,
                    )
                )
            return positions

        # clustered / overlap: arrange around the center.
        radius = 48 if position == "overlap" or visual_data.overlap else 130
        positions = []
        for index in range(count):
            angle = -math.pi / 2 + 2 * math.pi * index / count
            positions.append(
                (
                    CANVAS_SIZE / 2 + math.cos(angle) * radius,
                    CANVAS_SIZE / 2 + math.sin(angle) * radius,
                )
            )
        return positions
