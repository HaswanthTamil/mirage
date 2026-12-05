"""Output validation for rendered images and the challenge response."""

from __future__ import annotations

import base64
import binascii
import io

from PIL import Image

from ..schemas.common import ChallengeImage, ChallengeResponse, answer_matches_type
from .errors import OutputValidationError, RenderError
from .normalizer import (
    CANONICAL_DPI,
    CANONICAL_HEIGHT,
    CANONICAL_SIZE,
    CANONICAL_WIDTH,
)

MAX_INTERMEDIATE_PIXELS = 8192 * 8192


def validate_renderer_output(image: object) -> Image.Image:
    """Ensure a renderer returned a usable in-memory image."""

    if not isinstance(image, Image.Image):
        raise RenderError(
            "The renderer did not return a Pillow image; output was rejected."
        )
    if image.width <= 0 or image.height <= 0:
        raise RenderError("The renderer returned an empty image.")
    if image.width * image.height > MAX_INTERMEDIATE_PIXELS:
        raise RenderError("The renderer returned an excessively large image.")
    return image


def decode_base64_image(data: str) -> bytes:
    try:
        return base64.b64decode(data.encode("ascii"), validate=True)
    except (UnicodeEncodeError, binascii.Error, ValueError) as exc:
        raise OutputValidationError(
            "The challenge image is not valid base64."
        ) from exc


def verify_png_bytes(data: bytes) -> Image.Image:
    """Decode and verify every canonical PNG property."""

    if not data:
        raise OutputValidationError("The rendered PNG is empty.")
    try:
        with Image.open(io.BytesIO(data)) as image:
            image.load()
            if image.format != "PNG":
                raise OutputValidationError("The rendered image is not a PNG.")
            if image.size != CANONICAL_SIZE:
                raise OutputValidationError(
                    f"The rendered image is {image.width}x{image.height}; "
                    f"expected {CANONICAL_WIDTH}x{CANONICAL_HEIGHT}."
                )
            if image.mode != "RGB":
                raise OutputValidationError(
                    f"The rendered image mode is {image.mode}; expected RGB."
                )
            dpi = image.info.get("dpi")
            if not dpi or len(dpi) != 2:
                raise OutputValidationError("The rendered PNG is missing DPI metadata.")
            if round(float(dpi[0])) != CANONICAL_DPI or round(float(dpi[1])) != CANONICAL_DPI:
                raise OutputValidationError(
                    f"The rendered PNG DPI is {dpi}; expected "
                    f"{CANONICAL_DPI}x{CANONICAL_DPI}."
                )
            return image.copy()
    except OutputValidationError:
        raise
    except Exception as exc:
        raise OutputValidationError(
            "The rendered output could not be decoded as a PNG."
        ) from exc


def validate_challenge_response(response: ChallengeResponse) -> None:
    """Validate the universal response schema and image invariants."""

    if not isinstance(response.image, ChallengeImage):
        raise OutputValidationError("The response image payload is missing.")
    if not response.question.strip():
        raise OutputValidationError("The response question must not be empty.")
    if not answer_matches_type(response.answer, response.answer_type):
        raise OutputValidationError(
            "The response answer does not match the declared answer type."
        )
    png = decode_base64_image(response.image.data)
    verify_png_bytes(png)
