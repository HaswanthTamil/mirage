import base64
import io

import pytest
from PIL import Image

from app import generator

DRAFTS = {
    "chart_reasoning": {
        "domain": "chart_reasoning",
        "difficulty": "medium",
        "question": "Which category has the highest sales?",
        "answer": "Electronics",
        "answer_type": "string",
        "visual_data": {
            "chart_type": "bar",
            "title": "Quarterly sales",
            "x_label": "Category",
            "y_label": "Sales",
            "data": {"Electronics": 85, "Furniture": 45},
        },
    },
    "ocr": {
        "domain": "ocr",
        "difficulty": "easy",
        "question": "What is the reference code?",
        "answer": "INV-2841",
        "answer_type": "string",
        "visual_data": {"text": "INV-2841", "font_size": 64},
    },
    "object_recognition": {
        "domain": "object_recognition",
        "difficulty": "easy",
        "question": "How many shapes are visible?",
        "answer": 3,
        "answer_type": "integer",
        "visual_data": {"objects": "circle, square, triangle", "size": 110},
    },
    "spatial_reasoning": {
        "domain": "spatial_reasoning",
        "difficulty": "medium",
        "question": "Is the triangle inside the rectangle?",
        "answer": True,
        "answer_type": "boolean",
        "visual_data": {"containment": "inside", "overlap": "none"},
    },
    "pattern_recognition": {
        "domain": "pattern_recognition",
        "difficulty": "hard",
        "question": "Which shape comes next?",
        "answer": "Square",
        "answer_type": "string",
        "visual_data": {
            "sequence": "Circle, Square, Circle, ?",
            "grid": "2 x 2",
            "missing_element": "last position",
        },
    },
}


def decode(data: str) -> Image.Image:
    return Image.open(io.BytesIO(base64.b64decode(data)))


@pytest.mark.parametrize("domain", sorted(DRAFTS))
def test_every_domain_renders_the_canonical_image(domain):
    draft = DRAFTS[domain]
    challenge = generator.render_draft(draft)

    image = challenge["image"]
    assert image["format"] == "png"
    assert image["width"] == image["height"] == 1024
    assert image["color_mode"] == "RGB"
    assert image["dpi"] == 96

    decoded = decode(image["data"])
    assert decoded.size == (1024, 1024)
    assert decoded.mode == "RGB"
    assert decoded.format == "PNG"

    for key in (
        "domain",
        "difficulty",
        "question",
        "answer",
        "answer_type",
        "visual_data",
    ):
        assert challenge[key] == draft[key]


def test_rendering_is_deterministic():
    first = generator.render_draft(DRAFTS["chart_reasoning"])
    second = generator.render_draft(DRAFTS["chart_reasoning"])
    assert first == second


def test_different_visual_data_produces_different_images():
    first = generator.render_draft(DRAFTS["chart_reasoning"])
    second = generator.render_draft(
        {
            **DRAFTS["chart_reasoning"],
            "visual_data": {
                **DRAFTS["chart_reasoning"]["visual_data"],
                "data": {"Electronics": 10, "Furniture": 90},
            },
        }
    )
    assert first["image"]["data"] != second["image"]["data"]


def test_invalid_domain_is_rejected():
    with pytest.raises(generator.GeneratorError):
        generator.render_draft({**DRAFTS["ocr"], "domain": "not_a_domain"})


def test_invalid_difficulty_is_rejected():
    with pytest.raises(generator.GeneratorError):
        generator.render_draft({**DRAFTS["ocr"], "difficulty": "insane"})


def test_answer_type_mismatch_is_rejected():
    with pytest.raises(generator.GeneratorError):
        generator.render_draft({**DRAFTS["ocr"], "answer": 42})


def test_materialize_challenges_keeps_standardized_items_untouched():
    rendered = generator.render_draft(DRAFTS["ocr"])
    assert generator.materialize_challenges([rendered]) == [rendered]
