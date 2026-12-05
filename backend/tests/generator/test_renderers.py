"""Renderer-level and domain-schema validation tests."""

from __future__ import annotations

import pytest
from PIL import Image, ImageStat
from pydantic import ValidationError

from app.generator.core.errors import RenderError
from app.generator.core.registry import get_domain, list_domains
from app.generator.renderers.charts import ChartRenderer
from app.generator.renderers.objects import ObjectRenderer
from app.generator.renderers.ocr import OcrRenderer
from app.generator.renderers.patterns import PatternRenderer
from app.generator.renderers.spatial import SpatialRenderer
from app.generator.schemas.charts import ChartVisualData
from app.generator.schemas.objects import ObjectVisualData
from app.generator.schemas.ocr import OcrVisualData
from app.generator.schemas.patterns import PatternVisualData
from app.generator.schemas.spatial import SpatialVisualData


def _assert_visible(image: Image.Image) -> None:
    assert isinstance(image, Image.Image)
    assert image.size == (1024, 1024)
    deviation = ImageStat.Stat(image.convert("L")).stddev[0]
    assert deviation > 1.0, "rendered scene should not be blank"


def test_registry_contains_all_five_domains():
    assert [registration.id for registration in list_domains()] == [
        "chart_reasoning",
        "ocr",
        "object_recognition",
        "spatial_reasoning",
        "pattern_recognition",
    ]
    for registration in list_domains():
        assert registration.renderer_version


@pytest.mark.parametrize(
    ("domain", "visual_data"),
    [
        (
            "chart_reasoning",
            {
                "chart_type": "bar",
                "title": "Totals",
                "categories": ["A", "B", "C"],
                "values": [3, 9, 4],
            },
        ),
        ("ocr", {"text": "VISIBLE TEXT", "font_size": 52}),
        (
            "object_recognition",
            {"objects": "circle, square, triangle", "position": "grid"},
        ),
        (
            "spatial_reasoning",
            {"objects": "circle, triangle", "containment": "inside"},
        ),
        (
            "pattern_recognition",
            {"sequence": "Circle, Square, Circle, ?", "grid": "2 × 2"},
        ),
    ],
)
def test_each_registered_renderer_produces_a_visible_image(domain, visual_data):
    registration = get_domain(domain)
    validated = registration.schema.model_validate(visual_data)
    _assert_visible(registration.renderer.render(validated))


@pytest.mark.parametrize(
    ("renderer", "visual_data"),
    [
        (
            ChartRenderer,
            {
                "chart_type": "bar",
                "categories": "A, B",
                "values": "4, 8",
            },
        ),
        (OcrRenderer, {"text": "DICT INPUT", "font_size": 40}),
        (ObjectRenderer, {"objects": "circle, square"}),
        (SpatialRenderer, {"objects": "circle, triangle"}),
        (PatternRenderer, {"sequence": "Circle, Square, ?", "grid": "1 × 3"}),
    ],
)
def test_renderers_accept_plain_validated_mappings(renderer, visual_data):
    _assert_visible(renderer().render(visual_data))


@pytest.mark.parametrize("chart_type", ["bar", "line", "pie", "scatter", "histogram"])
def test_every_chart_type_renders(chart_type):
    data = ChartVisualData.model_validate(
        {
            "chart_type": chart_type,
            "title": f"{chart_type.title()} chart",
            "categories": ["A", "B", "C", "D"],
            "values": [10, 25, 17, 31],
        }
    )
    _assert_visible(ChartRenderer().render(data))


def test_chart_accepts_prd_data_mapping():
    data = ChartVisualData.model_validate(
        {
            "chart_type": "pie",
            "data": {"Electronics": 85, "Furniture": 45, "Clothing": 65},
        }
    )
    assert data.series == [
        ("Electronics", 85.0),
        ("Furniture", 45.0),
        ("Clothing", 65.0),
    ]


@pytest.mark.parametrize(
    "visual_data",
    [
        {"chart_type": "bar", "categories": "A, B", "values": "1"},
        {"chart_type": "pie", "categories": "A, B", "values": "-1, 2"},
        {"chart_type": "pie", "categories": "A", "values": "0"},
        {"chart_type": "bar", "data": {"A": 1}, "categories": "A", "values": "1"},
        {"chart_type": "radar", "data": {"A": 1}},
    ],
)
def test_invalid_chart_data_is_rejected(visual_data):
    with pytest.raises(ValidationError):
        ChartVisualData.model_validate(visual_data)


def test_chart_colors_are_validated():
    with pytest.raises(ValidationError):
        ChartVisualData.model_validate(
            {
                "chart_type": "bar",
                "categories": "A",
                "values": "1",
                "colors": ["not-a-color"],
            }
        )


def test_ocr_supports_multiple_regions():
    data = OcrVisualData.model_validate(
        {
            "text": "",
            "regions": [
                {"text": "TOP", "x": 0.5, "y": 0.3, "font_size": 40},
                {"text": "BOTTOM", "x": 0.5, "y": 0.7, "font_size": 40},
            ],
        }
    )
    rendered = OcrRenderer().render(data)
    _assert_visible(rendered)


def test_ocr_supports_noise_and_distortion():
    data = OcrVisualData.model_validate(
        {
            "text": "WAVE 123",
            "font_size": 56,
            "noise_level": 4,
            "distortion": 6,
            "blur": 1,
            "low_contrast": True,
        }
    )
    rendered = OcrRenderer().render(data)
    _assert_visible(rendered)


@pytest.mark.parametrize(
    "visual_data",
    [
        {"text": ""},
        {"text": "x", "foreground": "chartreuse"},
        {"text": "x", "background": "not-a-color"},
        {"text": "x", "font_size": 400},
        {"text": "x", "regions": [{"text": ""}]},
        {"text": "x", "unexpected": True},
    ],
)
def test_invalid_ocr_data_is_rejected(visual_data):
    with pytest.raises(ValidationError):
        OcrVisualData.model_validate(visual_data)


def test_object_scene_supports_absolute_coordinates_and_rotation():
    data = ObjectVisualData.model_validate(
        {
            "objects": [
                {"shape": "circle", "x": 0.25, "y": 0.25, "size": 120},
                {"shape": "rectangle", "x": 750, "y": 700, "size": 130, "rotation": 22},
            ]
        }
    )
    _assert_visible(ObjectRenderer().render(data))


def test_object_scene_rejects_unsupported_shape():
    with pytest.raises(ValidationError):
        ObjectVisualData.model_validate({"objects": "circle, banana"})


def test_object_scene_rejects_unrenderable_clipping():
    data = ObjectVisualData.model_validate(
        {"objects": "circle, square, triangle", "size": 900}
    )
    with pytest.raises(RenderError):
        ObjectRenderer().render(data)


def test_spatial_scene_supports_absolute_positions():
    data = SpatialVisualData.model_validate(
        {
            "objects": [
                {"shape": "rectangle", "x": 0.5, "y": 0.5, "size": 300},
                {"shape": "circle", "x": 0.7, "y": 0.5, "size": 90},
            ],
            "containment": "none",
        }
    )
    _assert_visible(SpatialRenderer().render(data))


@pytest.mark.parametrize("containment", ["inside", "outside", "none"])
@pytest.mark.parametrize("overlap", ["none", "partial", "full"])
def test_spatial_relationships_render(containment, overlap):
    data = SpatialVisualData.model_validate(
        {
            "objects": "circle, triangle, square",
            "containment": containment,
            "overlap": overlap,
            "orientation": "rotated left",
        }
    )
    _assert_visible(SpatialRenderer().render(data))


@pytest.mark.parametrize(
    "visual_data",
    [
        {"objects": "circle, banana"},
        {"objects": "circle", "containment": "around"},
        {"objects": "circle", "overlap": "sideways"},
        {"objects": "circle", "orientation": "sideways"},
    ],
)
def test_invalid_spatial_data_is_rejected(visual_data):
    with pytest.raises(ValidationError):
        SpatialVisualData.model_validate(visual_data)


@pytest.mark.parametrize(
    "pattern_type", ["alternating shapes", "alternating colors", "rotation", "symmetry", "grid"]
)
def test_pattern_types_render(pattern_type):
    data = PatternVisualData.model_validate(
        {
            "pattern_type": pattern_type,
            "sequence": "Circle, Square, Triangle, Circle, Square, Triangle",
            "grid": "2 × 3",
            "rotation": "45°",
        }
    )
    _assert_visible(PatternRenderer().render(data))


def test_pattern_missing_element_marker_is_applied():
    data = PatternVisualData.model_validate(
        {
            "sequence": "Circle, Square, Triangle, Circle",
            "grid": "2 × 2",
            "missing_element": "first",
        }
    )
    assert data.elements[0] == "?"


@pytest.mark.parametrize(
    "visual_data",
    [
        {"sequence": "", "grid": "2 × 2"},
        {"sequence": "Circle, Square, Triangle, Circle, Square", "grid": "2 × 2"},
        {"sequence": "Circle", "grid": "0 × 0"},
        {"sequence": "Circle, banana", "grid": "1 × 2"},
        {"sequence": "Circle", "grid": "2 × 2", "rotation": "forty"},
    ],
)
def test_invalid_pattern_data_is_rejected(visual_data):
    with pytest.raises(ValidationError):
        PatternVisualData.model_validate(visual_data)
