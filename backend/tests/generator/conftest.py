"""Shared pytest fixtures and valid sample payloads."""

from __future__ import annotations

from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.generator.main import app

VALID_VISUAL_DATA: dict[str, dict[str, Any]] = {
    "chart_reasoning": {
        "chart_type": "bar",
        "title": "Quarterly Sales",
        "x_label": "Category",
        "y_label": "Sales",
        "data": {"Electronics": 85, "Furniture": 45, "Clothing": 65},
    },
    "ocr": {
        "text": "NORTH / 284 / EAST",
        "font_size": 46,
        "rotation": 0,
        "noise_level": 2,
        "spacing": 8,
    },
    "object_recognition": {
        "objects": "circle, square, triangle",
        "color": "oxide",
        "position": "left to right",
        "size": 92,
        "rotation": 0,
    },
    "spatial_reasoning": {
        "objects": "circle, triangle, square",
        "relationship": "Triangle inside rectangle",
        "containment": "inside",
        "overlap": "none",
        "orientation": "upright",
    },
    "pattern_recognition": {
        "pattern_type": "alternating shapes",
        "sequence": "Circle, Square, Circle, ?",
        "grid": "2 × 3",
        "missing_element": "last position",
        "symmetry": "none",
        "rotation": "0°",
    },
}


def make_payload(domain: str, **overrides: Any) -> dict[str, Any]:
    payload: dict[str, Any] = {
        "domain": domain,
        "difficulty": "medium",
        "visual_data": VALID_VISUAL_DATA.get(domain, {}),
        "question": "Which user-authored question is preserved?",
        "answer": "preserved-answer",
        "answer_type": "string",
    }
    payload.update(overrides)
    return payload


@pytest.fixture()
def client() -> TestClient:
    with TestClient(app) as test_client:
        yield test_client
