"""Tests for the shared image normalization layer."""

from __future__ import annotations

import io

import pytest
from PIL import Image, ImageDraw

from app.generator.core.normalizer import (
    CANONICAL_HEIGHT,
    CANONICAL_SIZE,
    CANONICAL_WIDTH,
    encode_png,
    normalize_image,
)
from app.generator.core.validator import verify_png_bytes


def _solid(width: int, height: int, color: str = "#c0392b", mode: str = "RGB"):
    return Image.new(mode, (width, height), color)


def test_normalizer_pads_without_upscaling_small_images():
    source = _solid(200, 100, "#c0392b")
    normalized = normalize_image(source)
    assert normalized.size == CANONICAL_SIZE
    assert normalized.mode == "RGB"

    # A 200x100 source must be centered at its original size, not enlarged.
    assert normalized.getpixel((10, 10)) == (255, 255, 255)
    assert normalized.getpixel((510, 512)) == (192, 57, 43)
    assert normalized.getpixel((512, 400)) == (255, 255, 255)
    assert normalized.getpixel((512, 620)) == (255, 255, 255)


def test_normalizer_preserves_aspect_ratio_when_downscaling():
    source = Image.new("RGB", (2048, 1024), "#2c3e50")
    draw = ImageDraw.Draw(source)
    draw.rectangle((1024, 0, 2047, 1023), fill="#ecf0f1")

    normalized = normalize_image(source)
    assert normalized.size == CANONICAL_SIZE
    # The wide source becomes a 1024x512 band centered vertically.
    assert normalized.getpixel((10, 10)) == (255, 255, 255)
    assert normalized.getpixel((256, 512)) == (44, 62, 80)
    assert normalized.getpixel((768, 512)) == (236, 240, 241)


def test_normalizer_composites_transparency_over_white():
    source = Image.new("RGBA", (256, 256), (0, 0, 0, 0))
    draw = ImageDraw.Draw(source)
    draw.rectangle((64, 64, 191, 191), fill=(192, 57, 43, 255))
    normalized = normalize_image(source)
    assert normalized.mode == "RGB"
    assert normalized.getpixel((10, 10)) == (255, 255, 255)
    assert normalized.getpixel((512, 512)) == (192, 57, 43)


def test_normalizer_converts_non_rgb_modes():
    source = _solid(128, 128, 128, mode="L")
    normalized = normalize_image(source)
    assert normalized.mode == "RGB"
    assert normalized.size == CANONICAL_SIZE
    assert normalized.getpixel((512, 512)) == (128, 128, 128)


def test_encoded_png_has_canonical_properties():
    normalized = normalize_image(Image.new("RGB", (300, 300), "#111111"))
    png = encode_png(normalized)
    assert png.startswith(b"\x89PNG\r\n\x1a\n")
    decoded = verify_png_bytes(png)
    assert decoded.size == (CANONICAL_WIDTH, CANONICAL_HEIGHT)
    assert decoded.mode == "RGB"
    assert round(decoded.info["dpi"][0]) == 96
    assert round(decoded.info["dpi"][1]) == 96


def test_encoding_twice_is_byte_identical():
    normalized = normalize_image(Image.new("RGB", (1024, 1024), "#abcabc"))
    assert encode_png(normalized) == encode_png(normalized)


def test_normalizer_rejects_non_images():
    with pytest.raises(Exception):
        normalize_image("not an image")  # type: ignore[arg-type]


def test_zero_sized_image_is_rejected():
    with pytest.raises(Exception):
        normalize_image(Image.new("RGB", (0, 0), "#ffffff"))


def test_validator_rejects_wrong_dimensions():
    wrong = Image.new("RGB", (100, 100), "#ffffff")
    buffer = io.BytesIO()
    wrong.save(buffer, format="PNG", dpi=(96, 96))
    with pytest.raises(Exception):
        verify_png_bytes(buffer.getvalue())
