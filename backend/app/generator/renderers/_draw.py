"""Deterministic Pillow drawing helpers shared by all renderers."""

from __future__ import annotations

import math
from functools import lru_cache
from typing import Iterable, Sequence

from matplotlib import font_manager
from PIL import Image, ImageDraw, ImageFont

from ..core.errors import RenderError

PALETTE: dict[str, str] = {
    "oxide": "#c06445",
    "sage": "#527c74",
    "ochre": "#d2a84d",
    "blue": "#71849d",
    "ink": "#28302e",
    "paper": "#f5f4ef",
    "white": "#ffffff",
    "black": "#111111",
    "gray": "#7a807a",
    "grey": "#7a807a",
    "red": "#b3473f",
    "green": "#4d7c57",
    "yellow": "#d8b84a",
    "orange": "#c9793f",
    "purple": "#7c679b",
    "teal": "#3f7f83",
}

PALETTE_ORDER: tuple[str, ...] = (
    "#c06445",
    "#527c74",
    "#d2a84d",
    "#71849d",
    "#8a6f9e",
    "#b05a6b",
)

OUTLINE = "#20282b"


def rgba(color: str, alpha: int = 255) -> tuple[int, int, int, int]:
    value = color.strip().lstrip("#")
    if len(value) == 3:
        value = "".join(character * 2 for character in value)
    if len(value) != 6:
        raise RenderError(f"Invalid color value {color!r}.")
    return (
        int(value[0:2], 16),
        int(value[2:4], 16),
        int(value[4:6], 16),
        max(0, min(255, int(alpha))),
    )


def resolve_color(value: str | None, fallback: str = PALETTE["oxide"]) -> str:
    if not value:
        return fallback
    key = value.strip().lower()
    if key in PALETTE:
        return PALETTE[key]
    return value


def palette_color(base: str, index: int) -> str:
    """Choose a deterministic color from the base palette or a hex base."""

    key = (base or "").strip().lower()
    names = ("oxide", "sage", "ochre", "blue")
    if key in names:
        start = names.index(key)
        return PALETTE[names[(start + index) % len(names)]]
    if key in PALETTE:
        return PALETTE[key]
    return base


def blend(color_a: str, color_b: str, amount: float) -> str:
    """Blend two colors. ``amount`` 0 keeps a, 1 returns b."""

    amount = max(0.0, min(1.0, amount))
    a = rgba(color_a)
    b = rgba(color_b)
    mixed = tuple(round(a[i] * (1 - amount) + b[i] * amount) for i in range(3))
    return "#{:02x}{:02x}{:02x}".format(*mixed)


@lru_cache(maxsize=64)
def _font_path(family: str | None) -> str | None:
    families: list[str] = []
    if family:
        families.append(family)
    families.extend(["DejaVu Sans", "Liberation Sans", "Noto Sans", "Arial"])
    for candidate in families:
        try:
            return font_manager.findfont(
                font_manager.FontProperties(family=candidate),
                fallback_to_default=False,
            )
        except Exception:
            continue
    return None


@lru_cache(maxsize=128)
def get_font(size: int, family: str | None = None) -> ImageFont.FreeTypeFont:
    path = _font_path(family)
    if path:
        try:
            return ImageFont.truetype(path, max(1, int(size)))
        except OSError:
            pass
    try:
        return ImageFont.load_default(size=max(1, int(size)))  # type: ignore[return-value]
    except TypeError:  # pragma: no cover - older Pillow fallback
        return ImageFont.load_default()  # type: ignore[return-value]


def measure_text(
    draw: ImageDraw.ImageDraw,
    text: str,
    font: ImageFont.FreeTypeFont,
    spacing: int = 0,
) -> float:
    if not text:
        return 0.0
    width = sum(draw.textlength(character, font=font) for character in text)
    return float(width) + max(0, len(text) - 1) * spacing


def line_height(font: ImageFont.FreeTypeFont) -> int:
    ascent, descent = font.getmetrics()
    return int(ascent + descent)


def wrap_text(
    draw: ImageDraw.ImageDraw,
    text: str,
    font: ImageFont.FreeTypeFont,
    max_width: float,
    spacing: int = 0,
) -> list[str]:
    lines: list[str] = []
    for paragraph in text.split("\n"):
        if not paragraph:
            lines.append("")
            continue
        words = paragraph.split(" ")
        current = ""
        for word in words:
            candidate = word if not current else f"{current} {word}"
            if measure_text(draw, candidate, font, spacing) <= max_width:
                current = candidate
                continue
            if current:
                lines.append(current)
            if measure_text(draw, word, font, spacing) <= max_width:
                current = word
                continue
            part = ""
            for character in word:
                if measure_text(draw, part + character, font, spacing) <= max_width:
                    part += character
                else:
                    if part:
                        lines.append(part)
                    part = character
            current = part
        lines.append(current)
    return lines


def draw_text_line(
    draw: ImageDraw.ImageDraw,
    x: float,
    baseline_y: float,
    text: str,
    font: ImageFont.FreeTypeFont,
    fill: str | tuple[int, int, int, int],
    spacing: int = 0,
    alignment: str = "left",
) -> float:
    width = measure_text(draw, text, font, spacing)
    if alignment == "center":
        start_x = x - width / 2
    elif alignment == "right":
        start_x = x - width
    else:
        start_x = x

    cursor = start_x
    for character in text:
        draw.text((cursor, baseline_y), character, font=font, fill=fill, anchor="ls")
        cursor += draw.textlength(character, font=font) + spacing
    return width


def draw_text_block(
    base: Image.Image,
    text: str,
    *,
    center_x: float,
    center_y: float,
    font_size: int,
    family: str | None,
    fill: str | tuple[int, int, int, int],
    alignment: str = "center",
    spacing: int = 0,
    rotation: float = 0,
    max_width: float = 864,
    max_height: float = 720,
    min_size: int = 8,
) -> None:
    """Draw wrapped, optionally rotated text without cropping it."""

    layer = Image.new("RGBA", base.size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(layer)

    size = max(min_size, int(font_size))
    while True:
        font = get_font(size, family)
        lines = wrap_text(draw, text, font, max_width, spacing)
        block_height = line_height(font) * max(1, len(lines))
        if block_height <= max_height or size <= min_size:
            break
        size = max(min_size, size - (2 if size > 24 else 1))

    if block_height > max_height + 2:
        raise RenderError(
            "The OCR text cannot fit inside the canvas without cropping. "
            "Reduce the text length, font size, or spacing."
        )

    ascent, _ = font.getmetrics()
    line_h = line_height(font)
    top = center_y - block_height / 2
    if alignment == "left":
        anchor_x = center_x - max_width / 2
    elif alignment == "right":
        anchor_x = center_x + max_width / 2
    else:
        anchor_x = center_x

    for index, line in enumerate(lines):
        baseline = top + ascent + index * line_h
        draw_text_line(
            draw,
            anchor_x,
            baseline,
            line,
            font,
            fill,
            spacing=spacing,
            alignment=alignment,
        )

    if rotation:
        layer = layer.rotate(
            -rotation,
            resample=Image.Resampling.BICUBIC,
            center=(center_x, center_y),
        )
    base.alpha_composite(layer)


def draw_shape(
    base: Image.Image,
    shape: str,
    center_x: float,
    center_y: float,
    width: float,
    height: float,
    *,
    fill: str | tuple[int, int, int, int],
    outline: str | tuple[int, int, int, int] | None = OUTLINE,
    outline_width: int = 3,
    rotation: float = 0,
    sides: int = 5,
    opacity: float = 1.0,
) -> None:
    """Draw one geometric shape, rotating it safely on a transparent tile."""

    width = max(1, int(round(width)))
    height = max(1, int(round(height)))
    pad = max(4, int(max(width, height) * 0.08) + outline_width + 2)
    tile = Image.new("RGBA", (width + 2 * pad, height + 2 * pad), (0, 0, 0, 0))
    draw = ImageDraw.Draw(tile)
    box = (pad, pad, pad + width, pad + height)

    fill_value: str | tuple[int, int, int, int] = fill
    if not isinstance(fill, tuple):
        fill_value = rgba(fill, int(255 * max(0.0, min(1.0, opacity))))
    outline_value = outline
    if isinstance(outline, str):
        outline_value = rgba(outline)

    if shape in {"circle", "ellipse"}:
        draw.ellipse(box, fill=fill_value, outline=outline_value, width=outline_width)
    elif shape == "square":
        side = min(width, height)
        left = (tile.width - side) // 2
        top = (tile.height - side) // 2
        draw.rectangle(
            (left, top, left + side, top + side),
            fill=fill_value,
            outline=outline_value,
            width=outline_width,
        )
    elif shape == "rectangle":
        draw.rectangle(box, fill=fill_value, outline=outline_value, width=outline_width)
    elif shape == "triangle":
        points = [
            (pad + width / 2, pad),
            (pad + width, pad + height),
            (pad, pad + height),
        ]
        draw.polygon(points, fill=fill_value)
        if outline_value is not None:
            draw.line(points + [points[0]], fill=outline_value, width=outline_width, joint="curve")
    elif shape == "diamond":
        points = [
            (pad + width / 2, pad),
            (pad + width, pad + height / 2),
            (pad + width / 2, pad + height),
            (pad, pad + height / 2),
        ]
        draw.polygon(points, fill=fill_value)
        if outline_value is not None:
            draw.line(points + [points[0]], fill=outline_value, width=outline_width, joint="curve")
    elif shape == "polygon":
        count = max(3, min(12, sides))
        points = []
        for index in range(count):
            angle = -math.pi / 2 + (2 * math.pi * index / count)
            points.append(
                (
                    pad + width / 2 + math.cos(angle) * width / 2,
                    pad + height / 2 + math.sin(angle) * height / 2,
                )
            )
        draw.polygon(points, fill=fill_value)
        if outline_value is not None:
            draw.line(points + [points[0]], fill=outline_value, width=outline_width, joint="curve")
    else:
        raise RenderError(f"Unsupported shape {shape!r}.")

    if rotation:
        tile = tile.rotate(
            -rotation,
            resample=Image.Resampling.BICUBIC,
            expand=True,
        )

    left = int(round(center_x - tile.width / 2))
    top = int(round(center_y - tile.height / 2))
    if left < 0 or top < 0 or left + tile.width > base.width or top + tile.height > base.height:
        raise RenderError(
            "A rendered object falls outside the 1024x1024 canvas. "
            "Reduce its size or move its coordinates inward."
        )
    base.alpha_composite(tile, (left, top))


def draw_centered_text(
    draw: ImageDraw.ImageDraw,
    text: str,
    center_x: float,
    center_y: float,
    *,
    font_size: int,
    family: str | None = None,
    fill: str = PALETTE["ink"],
) -> None:
    font = get_font(font_size, family)
    draw.text(
        (center_x, center_y),
        text,
        font=font,
        fill=fill,
        anchor="mm",
    )
