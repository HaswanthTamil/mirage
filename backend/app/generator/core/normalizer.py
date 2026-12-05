"""Canonical image normalization for every domain renderer."""

from __future__ import annotations

import io

from PIL import Image

from .errors import OutputValidationError, RenderError

CANONICAL_WIDTH = 1024
CANONICAL_HEIGHT = 1024
CANONICAL_SIZE = (CANONICAL_WIDTH, CANONICAL_HEIGHT)
CANONICAL_DPI = 96
DEFAULT_BACKGROUND = "#FFFFFF"


def _to_rgb(image: Image.Image, background: str) -> Image.Image:
    if image.mode == "RGB":
        return image.copy()

    has_alpha = image.mode in {"RGBA", "LA", "PA"} or "transparency" in image.info
    if has_alpha:
        rgba = image.convert("RGBA")
        canvas = Image.new("RGBA", rgba.size, background)
        canvas.alpha_composite(rgba)
        return canvas.convert("RGB")
    return image.convert("RGB")


def normalize_image(
    image: Image.Image,
    *,
    background: str = DEFAULT_BACKGROUND,
) -> Image.Image:
    """Fit an image inside the 1024x1024 canvas without cropping or upscaling."""

    if not isinstance(image, Image.Image):
        raise RenderError("The renderer did not return an image object.")
    if image.width <= 0 or image.height <= 0:
        raise RenderError("The renderer returned an empty image.")

    rgb = _to_rgb(image, background)
    width, height = rgb.size

    scale = min(
        1.0,
        CANONICAL_WIDTH / width,
        CANONICAL_HEIGHT / height,
    )
    if scale < 1.0:
        resized = (
            max(1, int(round(width * scale))),
            max(1, int(round(height * scale))),
        )
        rgb = rgb.resize(resized, Image.Resampling.LANCZOS)

    canvas = Image.new("RGB", CANONICAL_SIZE, background)
    offset_x = (CANONICAL_WIDTH - rgb.width) // 2
    offset_y = (CANONICAL_HEIGHT - rgb.height) // 2
    canvas.paste(rgb, (offset_x, offset_y))
    canvas.info["dpi"] = (CANONICAL_DPI, CANONICAL_DPI)
    return canvas


def encode_png(image: Image.Image) -> bytes:
    """Encode a normalized RGB image as a deterministic PNG byte stream."""

    if image.size != CANONICAL_SIZE or image.mode != "RGB":
        raise OutputValidationError(
            "Only normalized 1024x1024 RGB images can be encoded."
        )
    buffer = io.BytesIO()
    try:
        image.save(
            buffer,
            format="PNG",
            dpi=(CANONICAL_DPI, CANONICAL_DPI),
            optimize=False,
            compress_level=6,
        )
        return buffer.getvalue()
    finally:
        buffer.close()
