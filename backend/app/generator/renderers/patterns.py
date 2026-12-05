"""NumPy/Pillow-based pattern recognition renderer."""

from __future__ import annotations

from PIL import Image, ImageDraw

from ..schemas.patterns import PatternVisualData
from ._draw import (
    PALETTE_ORDER,
    draw_centered_text,
    draw_shape,
    resolve_color,
    rgba,
)

CANVAS_SIZE = 1024
BACKGROUND = "#FFFFFF"
CELL_FILL = "#f5f4ef"
CELL_ALT = "#ecebe3"
CELL_BORDER = "#c9c5b9"


class PatternRenderer:
    """Render repeating shape, color, rotation, and grid patterns."""

    def render(self, visual_data: PatternVisualData) -> Image.Image:
        if isinstance(visual_data, dict):
            visual_data = PatternVisualData.model_validate(visual_data)
        background = resolve_color(visual_data.background, BACKGROUND)
        canvas = Image.new("RGBA", (CANVAS_SIZE, CANVAS_SIZE), rgba(background))
        draw = ImageDraw.Draw(canvas)

        rows, columns = visual_data.cells
        sequence = visual_data.elements
        total = rows * columns

        available = 784
        cell_size = min(available / columns, available / rows, 214)
        grid_width = cell_size * columns
        grid_height = cell_size * rows
        origin_x = (CANVAS_SIZE - grid_width) / 2
        origin_y = (CANVAS_SIZE - grid_height) / 2

        colors = (
            [resolve_color(color) for color in visual_data.colors]
            if visual_data.colors
            else list(PALETTE_ORDER)
        )

        for index in range(total):
            row = index // columns
            column = index % columns
            cell_left = origin_x + column * cell_size
            cell_top = origin_y + row * cell_size
            fill = CELL_ALT if (row + column) % 2 else CELL_FILL
            draw.rectangle(
                (cell_left + 2, cell_top + 2, cell_left + cell_size - 2, cell_top + cell_size - 2),
                fill=rgba(fill),
                outline=rgba(CELL_BORDER),
                width=2,
            )

            if index >= len(sequence):
                continue

            center_x = cell_left + cell_size / 2
            center_y = cell_top + cell_size / 2
            item = sequence[index]
            if item == "?":
                draw_centered_text(
                    draw,
                    "?",
                    center_x,
                    center_y + 2,
                    font_size=int(cell_size * 0.44),
                    fill="#28302e",
                )
                continue

            mirror_index = self._mirror_index(
                index, row, column, rows, columns, visual_data, total
            )
            color_index = self._color_index(
                index, row, column, rows, columns, visual_data, mirror_index
            )
            fill_color = colors[color_index % len(colors)]
            rotation = self._rotation(index, visual_data)
            shape_size = cell_size * 0.52
            draw_shape(
                canvas,
                item,
                center_x,
                center_y,
                shape_size,
                shape_size,
                fill=fill_color,
                rotation=rotation,
                sides=5,
            )

        return canvas

    def _mirror_index(
        self,
        index: int,
        row: int,
        column: int,
        rows: int,
        columns: int,
        visual_data: PatternVisualData,
        total: int,
    ) -> int:
        if visual_data.pattern_type != "symmetry":
            return index
        if visual_data.symmetry == "horizontal":
            return row * columns + (columns - 1 - column)
        if visual_data.symmetry == "vertical":
            return (rows - 1 - row) * columns + column
        if visual_data.symmetry == "radial":
            return (index + total // 2) % total
        return index

    def _color_index(
        self,
        index: int,
        row: int,
        column: int,
        rows: int,
        columns: int,
        visual_data: PatternVisualData,
        mirror_index: int,
    ) -> int:
        if visual_data.pattern_type == "alternating colors":
            return index % 2
        if visual_data.pattern_type == "grid":
            return (row + column) % 2
        if visual_data.pattern_type == "symmetry":
            return mirror_index % 4
        if visual_data.pattern_type == "rotation":
            return 0
        return index % 4

    def _rotation(self, index: int, visual_data: PatternVisualData) -> float:
        if visual_data.pattern_type == "rotation":
            return (visual_data.rotation_degrees * index) % 360
        return 0.0
