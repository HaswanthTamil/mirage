"""Pillow-based OCR scene renderer."""

from __future__ import annotations

import math
import random

from PIL import Image, ImageDraw, ImageFilter

from ..schemas.ocr import OcrVisualData
from ._draw import (
    blend,
    draw_text_block,
    resolve_color,
    rgba,
)

CANVAS_SIZE = 1024
SAFE_MARGIN = 80


class OcrRenderer:
    """Render user-provided text with typography and degradations."""

    def render(self, visual_data: OcrVisualData) -> Image.Image:
        if isinstance(visual_data, dict):
            visual_data = OcrVisualData.model_validate(visual_data)
        background = resolve_color(visual_data.background, "#FFFFFF")
        foreground = resolve_color(visual_data.foreground, "#1f2933")
        if visual_data.low_contrast:
            foreground = blend(foreground, background, 0.58)

        canvas = Image.new("RGBA", (CANVAS_SIZE, CANVAS_SIZE), rgba(background))

        regions = visual_data.regions or []
        if regions:
            count = len(regions)
            for index, region in enumerate(regions):
                center_x = (
                    region.x * CANVAS_SIZE
                    if region.x is not None
                    else CANVAS_SIZE / 2
                )
                center_y = (
                    region.y * CANVAS_SIZE
                    if region.y is not None
                    else CANVAS_SIZE * (index + 1) / (count + 1)
                )
                draw_text_block(
                    canvas,
                    region.text,
                    center_x=center_x,
                    center_y=max(80, min(CANVAS_SIZE - 80, center_y)),
                    font_size=region.font_size,
                    family=visual_data.font_family,
                    fill=foreground,
                    alignment=region.alignment,
                    spacing=region.spacing,
                    rotation=region.rotation,
                    max_width=CANVAS_SIZE - 2 * SAFE_MARGIN,
                    max_height=min(320, CANVAS_SIZE - 2 * SAFE_MARGIN),
                )
        else:
            draw_text_block(
                canvas,
                visual_data.text,
                center_x=CANVAS_SIZE / 2,
                center_y=CANVAS_SIZE / 2,
                font_size=visual_data.font_size,
                family=visual_data.font_family,
                fill=foreground,
                alignment=visual_data.alignment,
                spacing=visual_data.spacing,
                rotation=visual_data.rotation,
                max_width=CANVAS_SIZE - 2 * SAFE_MARGIN,
                max_height=CANVAS_SIZE - 2 * SAFE_MARGIN,
            )

        if visual_data.noise > 0:
            self._add_noise(canvas, visual_data, background, foreground)

        if visual_data.distortion > 0:
            canvas = self._apply_wave(canvas, visual_data.distortion, background)

        if visual_data.blur > 0:
            canvas = canvas.filter(ImageFilter.GaussianBlur(radius=visual_data.blur))

        return canvas

    def _apply_wave(
        self,
        canvas: Image.Image,
        amount: float,
        background: str,
    ) -> Image.Image:
        """Apply a deterministic horizontal wave without cropping content."""

        width, height = canvas.size
        result = Image.new("RGBA", canvas.size, rgba(background))
        for y in range(height):
            offset = int(
                math.sin((y / max(1, height - 1)) * 2 * math.pi * 3.0) * amount
            )
            row = canvas.crop((0, y, width, y + 1))
            result.paste(row, (offset, y))
        return result

    def _add_noise(
        self,
        canvas: Image.Image,
        visual_data: OcrVisualData,
        background: str,
        foreground: str,
    ) -> None:
        generator = random.Random(visual_data.seed)
        overlay = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
        draw = ImageDraw.Draw(overlay)
        count = int(max(0.0, min(1.0, visual_data.noise)) * 4500)
        noise_color = blend(foreground, background, 0.45)
        for _ in range(count):
            x = generator.randint(0, CANVAS_SIZE - 1)
            y = generator.randint(0, CANVAS_SIZE - 1)
            radius = generator.randint(1, 3)
            alpha = generator.randint(20, 90)
            draw.ellipse(
                (x - radius, y - radius, x + radius, y + radius),
                fill=rgba(noise_color, alpha),
            )
        canvas.alpha_composite(overlay)
