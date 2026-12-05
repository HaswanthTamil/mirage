"""Determinism and visual-variation tests."""

from __future__ import annotations

import base64
import io
from copy import deepcopy

import numpy as np
import pytest
from PIL import Image

from app.generator.schemas.common import ChallengeRequest
from app.generator.services.challenge_builder import build_challenge

from .conftest import VALID_VISUAL_DATA, make_payload

ALL_DOMAINS = [
    "chart_reasoning",
    "ocr",
    "object_recognition",
    "spatial_reasoning",
    "pattern_recognition",
]

ALTERNATE_VISUAL_DATA = {
    "chart_reasoning": {
        "chart_type": "line",
        "title": "Monthly trend",
        "x_label": "Month",
        "y_label": "Units",
        "data": {"Jan": 12, "Feb": 41, "Mar": 27, "Apr": 60},
    },
    "ocr": {
        "text": "DELTA 9071 SOUTH",
        "font_size": 38,
        "rotation": 8,
        "noise_level": 5,
        "spacing": 3,
    },
    "object_recognition": {
        "objects": "rectangle, diamond, polygon, circle",
        "color": "sage",
        "position": "grid",
        "size": 110,
        "rotation": 15,
    },
    "spatial_reasoning": {
        "objects": "triangle, square",
        "relationship": "Square outside triangle",
        "containment": "outside",
        "overlap": "partial",
        "orientation": "rotated right",
    },
    "pattern_recognition": {
        "pattern_type": "rotation",
        "sequence": "Triangle, Triangle, Triangle, ?",
        "grid": "2 × 2",
        "missing_element": "last position",
        "symmetry": "none",
        "rotation": "45°",
    },
}


def _generate(payload: dict) -> bytes:
    request = ChallengeRequest.model_validate(payload)
    response = build_challenge(request)
    return base64.b64decode(response.image.data, validate=True)


def _image_array(data: bytes) -> np.ndarray:
    with Image.open(io.BytesIO(data)) as image:
        image.load()
        return np.asarray(image.convert("RGB"), dtype=np.int16)


@pytest.mark.parametrize("domain", ALL_DOMAINS)
def test_identical_inputs_produce_identical_bytes(domain):
    payload = make_payload(domain)
    first = _generate(payload)
    second = _generate(deepcopy(payload))
    assert first == second


@pytest.mark.parametrize("domain", ALL_DOMAINS)
def test_different_visual_inputs_produce_meaningful_pixel_changes(domain):
    first = _image_array(_generate(make_payload(domain)))
    second = _image_array(
        _generate(make_payload(domain, visual_data=ALTERNATE_VISUAL_DATA[domain]))
    )
    difference = np.abs(first - second)
    assert difference.mean() > 1.0, "visual inputs should change the rendered pixels"
    assert (difference > 20).mean() > 0.002, "a meaningful region of the image changed"


def test_only_question_and_answer_variation_does_not_affect_the_image():
    baseline = _generate(make_payload("ocr"))
    changed_metadata = _generate(
        make_payload(
            "ocr",
            question="A completely different user-authored question?",
            answer="DIFFERENT",
        )
    )
    assert baseline == changed_metadata


def test_different_ocr_text_renders_different_pixels():
    first_payload = make_payload(
        "ocr", visual_data={"text": "ALPHA", "font_size": 48}
    )
    second_payload = make_payload(
        "ocr", visual_data={"text": "OMEGA", "font_size": 48}
    )
    difference = np.abs(
        _image_array(_generate(first_payload)) - _image_array(_generate(second_payload))
    )
    assert difference.mean() > 0.2
    assert (difference > 20).mean() > 0.0005


def test_different_chart_values_are_visually_distinct():
    first = make_payload(
        "chart_reasoning",
        visual_data={
            "chart_type": "bar",
            "categories": "A, B, C",
            "values": "10, 20, 30",
        },
    )
    second = make_payload(
        "chart_reasoning",
        visual_data={
            "chart_type": "bar",
            "categories": "A, B, C",
            "values": "30, 10, 20",
        },
    )
    difference = np.abs(_image_array(_generate(first)) - _image_array(_generate(second)))
    assert difference.mean() > 1.0


def test_valid_visual_data_copies_are_not_mutated():
    payload = make_payload("chart_reasoning")
    original = deepcopy(payload)
    _generate(payload)
    assert payload == original
    assert VALID_VISUAL_DATA["chart_reasoning"] is not None
