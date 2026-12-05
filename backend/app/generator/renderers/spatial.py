"""Pillow-based spatial reasoning renderer."""

from __future__ import annotations

from PIL import Image, ImageDraw

from ..core.errors import RenderError
from ..schemas.objects import SceneObject
from ..schemas.spatial import SpatialVisualData
from ._draw import draw_shape, palette_color, resolve_color, rgba

CANVAS_SIZE = 1024
BACKGROUND = "#FFFFFF"
DOT_COLOR = "#d9d5ca"
CONTAINER = (212, 252, 812, 772)


class SpatialRenderer:
    """Render objects with containment, overlap, and orientation cues."""

    def render(self, visual_data: SpatialVisualData) -> Image.Image:
        if isinstance(visual_data, dict):
            visual_data = SpatialVisualData.model_validate(visual_data)
        background = resolve_color(visual_data.background, BACKGROUND)
        canvas = Image.new("RGBA", (CANVAS_SIZE, CANVAS_SIZE), rgba(background))
        self._draw_dot_grid(canvas)

        objects = visual_data.scene_objects
        absolute = any(obj.x is not None or obj.y is not None for obj in objects)

        if absolute:
            self._render_absolute(canvas, visual_data, objects)
        else:
            self._render_relative(canvas, visual_data, objects)
        return canvas

    def _draw_dot_grid(self, canvas: Image.Image) -> None:
        overlay = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
        draw = ImageDraw.Draw(overlay)
        color = rgba(DOT_COLOR, 110)
        for x in range(48, CANVAS_SIZE, 64):
            for y in range(48, CANVAS_SIZE, 64):
                draw.ellipse((x - 2, y - 2, x + 2, y + 2), fill=color)
        canvas.alpha_composite(overlay)

    def _coordinate(self, value: float | None, fallback: float) -> float:
        if value is None:
            return fallback
        return value * CANVAS_SIZE if value <= 1 else value

    def _dimensions(self, obj: SceneObject) -> tuple[float, float]:
        base = float(obj.size)
        if obj.shape == "rectangle":
            width = float(obj.width) if obj.width is not None else base * 1.45
            height = float(obj.height) if obj.height is not None else base * 0.82
        elif obj.shape == "ellipse":
            width = float(obj.width) if obj.width is not None else base * 1.35
            height = float(obj.height) if obj.height is not None else base * 0.82
        else:
            width = float(obj.width) if obj.width is not None else base
            height = float(obj.height) if obj.height is not None else base
        return width, height

    def _orientation_rotation(self, visual_data: SpatialVisualData) -> float:
        if visual_data.orientation == "rotated left":
            return -35.0
        if visual_data.orientation == "rotated right":
            return 35.0
        return 0.0

    def _render_absolute(
        self,
        canvas: Image.Image,
        visual_data: SpatialVisualData,
        objects: list[SceneObject],
    ) -> None:
        rotation_default = self._orientation_rotation(visual_data)
        for index, obj in enumerate(objects):
            center_x = self._coordinate(
                obj.x, CANVAS_SIZE * (index + 1) / (len(objects) + 1)
            )
            center_y = self._coordinate(
                obj.y, CANVAS_SIZE * (index + 1) / (len(objects) + 1)
            )
            width, height = self._dimensions(obj)
            draw_shape(
                canvas,
                obj.shape,
                center_x,
                center_y,
                width,
                height,
                fill=obj.color or palette_color("sage", index),
                rotation=obj.rotation or rotation_default,
                sides=obj.sides,
                opacity=obj.opacity,
            )

    def _render_relative(
        self,
        canvas: Image.Image,
        visual_data: SpatialVisualData,
        objects: list[SceneObject],
    ) -> None:
        draw = ImageDraw.Draw(canvas)
        left, top, right, bottom = CONTAINER
        center_x = (left + right) / 2
        center_y = (top + bottom) / 2
        rotation_default = self._orientation_rotation(visual_data)

        if visual_data.containment != "none":
            draw.rectangle(
                (left, top, right, bottom),
                outline=rgba("#28302e"),
                width=5,
            )

        dimensions = [self._dimensions(obj) for obj in objects]
        count = len(objects)

        if visual_data.containment == "outside":
            inside_count = max(0, count - 1)
            outside_index = count - 1
        else:
            inside_count = count
            outside_index = -1

        if visual_data.containment == "none":
            available_left, available_right = 132, 892
        else:
            available_left, available_right = left + 60, right - 60

        inside_positions: list[tuple[float, float]] = []
        if inside_count == 1:
            inside_positions.append((center_x, center_y))
        elif inside_count > 1:
            widths = [dimensions[index][0] for index in range(inside_count)]
            if visual_data.overlap == "partial" and inside_count >= 2:
                first_width = widths[0]
                start = center_x - first_width * 0.75
                step = max(first_width * 0.55, 40.0)
                inside_positions = [
                    (start + index * step, center_y) for index in range(inside_count)
                ]
            elif visual_data.overlap == "full" and inside_count >= 2:
                inside_positions = [
                    (
                        center_x + (index - (inside_count - 1) / 2) * 28,
                        center_y,
                    )
                    for index in range(inside_count)
                ]
            else:
                total_width = sum(widths) + 36 * (inside_count - 1)
                available = available_right - available_left
                if total_width > available:
                    raise RenderError(
                        "Objects do not fit inside the spatial scene. Reduce "
                        "their size or use fewer objects."
                    )
                cursor = center_x - total_width / 2
                for index, width in enumerate(widths):
                    inside_positions.append((cursor + width / 2, center_y))
                    cursor += width + 36

        for index in range(inside_count):
            obj = objects[index]
            width, height = dimensions[index]
            position_x, position_y = inside_positions[index]
            draw_shape(
                canvas,
                obj.shape,
                position_x,
                position_y,
                width,
                height,
                fill=obj.color or palette_color("sage", index),
                rotation=obj.rotation or rotation_default,
                sides=obj.sides,
                opacity=obj.opacity,
            )

        if outside_index >= 0:
            obj = objects[outside_index]
            width, height = dimensions[outside_index]
            outside_x = right + 32 + width / 2
            outside_y = center_y
            if outside_x + width / 2 > CANVAS_SIZE - 24:
                outside_x = center_x
                outside_y = bottom + 32 + height / 2
            if (
                outside_x - width / 2 < 24
                or outside_x + width / 2 > CANVAS_SIZE - 24
                or outside_y - height / 2 < 24
                or outside_y + height / 2 > CANVAS_SIZE - 24
            ):
                raise RenderError(
                    "The outside object does not fit within the canvas."
                )
            draw_shape(
                canvas,
                obj.shape,
                outside_x,
                outside_y,
                width,
                height,
                fill=obj.color or palette_color("sage", outside_index),
                rotation=obj.rotation or rotation_default,
                sides=obj.sides,
                opacity=obj.opacity,
            )
