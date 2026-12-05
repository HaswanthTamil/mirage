"""Contract tests for the generation API."""

from __future__ import annotations

import base64
import io

import pytest
from PIL import Image

from app.generator.core import registry

from .conftest import VALID_VISUAL_DATA, make_payload

ALL_DOMAINS = [
    "chart_reasoning",
    "ocr",
    "object_recognition",
    "spatial_reasoning",
    "pattern_recognition",
]

CANONICAL_KEYS = {
    "image",
    "question",
    "answer",
    "answer_type",
    "difficulty",
    "domain",
}


def test_domains_endpoint_lists_every_domain(client):
    response = client.get("/api/v1/domains")
    assert response.status_code == 200
    domains = response.json()["domains"]
    assert [item["id"] for item in domains] == ALL_DOMAINS
    assert all(item["description"] for item in domains)
    assert all(item["schema_url"] for item in domains)


@pytest.mark.parametrize("domain", ALL_DOMAINS)
def test_domain_schema_endpoint(client, domain):
    response = client.get(f"/api/v1/domains/{domain}/schema")
    assert response.status_code == 200
    body = response.json()
    assert body["domain"] == domain
    assert body["schema"]["type"] == "object"
    assert "properties" in body["schema"]


def test_unknown_domain_schema_returns_404(client):
    response = client.get("/api/v1/domains/not_a_domain/schema")
    assert response.status_code == 404
    assert response.json()["error"]["code"] == "UNSUPPORTED_DOMAIN"


@pytest.mark.parametrize("domain", ALL_DOMAINS)
def test_every_domain_returns_the_canonical_contract(client, domain):
    payload = make_payload(domain)
    response = client.post("/api/v1/generate", json=payload)
    assert response.status_code == 200, response.text
    body = response.json()

    assert set(body) == CANONICAL_KEYS
    assert body["question"] == payload["question"]
    assert body["answer"] == payload["answer"]
    assert body["answer_type"] == "string"
    assert body["difficulty"] == "medium"
    assert body["domain"] == domain

    image = body["image"]
    assert image["format"] == "png"
    assert image["width"] == 1024
    assert image["height"] == 1024
    assert image["color_mode"] == "RGB"
    assert image["dpi"] == 96

    raw = base64.b64decode(image["data"], validate=True)
    with Image.open(io.BytesIO(raw)) as rendered:
        rendered.load()
        assert rendered.format == "PNG"
        assert rendered.size == (1024, 1024)
        assert rendered.mode == "RGB"
        assert round(rendered.info["dpi"][0]) == 96
        assert round(rendered.info["dpi"][1]) == 96


def test_challenge_studio_compatibility_route_carries_visual_data(client):
    payload = make_payload("ocr")
    response = client.post("/api/v1/challenges/standardized", json=payload)
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["visual_data"] == payload["visual_data"]
    assert body["answer_type"] == "string"


def test_frontend_string_series_payload_is_accepted(client):
    payload = make_payload(
        "chart_reasoning",
        visual_data={
            "chart_type": "line",
            "title": "Category totals",
            "categories": "A, B, C, D",
            "values": "28, 52, 39, 76",
            "x_label": "Category",
            "y_label": "Value",
        },
    )
    response = client.post("/api/v1/generate", json=payload)
    assert response.status_code == 200, response.text


def test_unsupported_domain_returns_404(client):
    payload = make_payload("not_a_domain")
    response = client.post("/api/v1/generate", json=payload)
    assert response.status_code == 404
    body = response.json()
    assert body["error"]["code"] == "UNSUPPORTED_DOMAIN"
    assert body["error"]["message"]


def test_invalid_difficulty_is_rejected(client):
    payload = make_payload("ocr", difficulty="impossible")
    response = client.post("/api/v1/generate", json=payload)
    assert response.status_code == 400
    assert response.json()["error"]["code"] == "INVALID_REQUEST"


def test_invalid_domain_data_is_rejected(client):
    payload = make_payload(
        "chart_reasoning",
        visual_data={"chart_type": "bar", "title": "Missing series"},
    )
    response = client.post("/api/v1/generate", json=payload)
    assert response.status_code == 422
    body = response.json()
    assert body["error"]["code"] == "INVALID_DOMAIN_DATA"
    assert body["error"]["details"]


@pytest.mark.parametrize(
    ("answer", "answer_type"),
    [
        ("five", "int"),
        (True, "int"),
        (5, "boolean"),
        (5, "string"),
        (None, "string"),
    ],
)
def test_answer_type_mismatch_is_rejected(client, answer, answer_type):
    payload = make_payload("ocr", answer=answer, answer_type=answer_type)
    response = client.post("/api/v1/generate", json=payload)
    assert response.status_code == 400
    assert response.json()["error"]["code"] == "INVALID_REQUEST"


def test_integer_answer_is_preserved(client):
    payload = make_payload(
        "chart_reasoning",
        answer=85,
        answer_type="int",
    )
    response = client.post("/api/v1/generate", json=payload)
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["answer"] == 85
    assert isinstance(body["answer"], int)
    assert body["answer_type"] == "int"


def test_boolean_answer_is_preserved(client):
    payload = make_payload("pattern_recognition", answer=False, answer_type="boolean")
    response = client.post("/api/v1/generate", json=payload)
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["answer"] is False
    assert body["answer_type"] == "boolean"


def test_empty_question_is_rejected(client):
    payload = make_payload("ocr", question="   \n\t ")
    response = client.post("/api/v1/generate", json=payload)
    assert response.status_code == 400
    assert response.json()["error"]["code"] == "INVALID_REQUEST"


def test_unknown_common_field_is_rejected(client):
    payload = make_payload("ocr", unexpected=123)
    response = client.post("/api/v1/generate", json=payload)
    assert response.status_code == 400
    assert response.json()["error"]["code"] == "INVALID_REQUEST"


def test_corrupt_renderer_output_is_rejected(client, monkeypatch):
    registration = registry.get_domain("chart_reasoning")
    monkeypatch.setattr(
        registration.renderer,
        "render",
        lambda _visual_data: "definitely not an image",
    )
    response = client.post("/api/v1/generate", json=make_payload("chart_reasoning"))
    assert response.status_code == 422
    body = response.json()
    assert body["error"]["code"] in {"UNRENDERABLE_CHALLENGE", "INVALID_RENDERED_IMAGE"}


def test_renderer_failure_is_reported_as_unrenderable(client, monkeypatch):
    registration = registry.get_domain("ocr")

    def explode(_visual_data):
        raise RuntimeError("synthetic renderer failure")

    monkeypatch.setattr(registration.renderer, "render", explode)
    response = client.post("/api/v1/generate", json=make_payload("ocr"))
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "UNRENDERABLE_CHALLENGE"


@pytest.mark.parametrize("domain", ALL_DOMAINS)
def test_visual_data_schema_matches_registered_domain(client, domain):
    assert VALID_VISUAL_DATA[domain] is not None
    response = client.get(f"/api/v1/domains/{domain}/schema")
    assert response.json()["schema"]["additionalProperties"] is False


def test_malformed_json_is_rejected_as_invalid_request(client):
    response = client.post(
        "/api/v1/generate",
        content=b"{not valid json",
        headers={"content-type": "application/json"},
    )
    assert response.status_code == 400
    assert response.json()["error"]["code"] == "INVALID_REQUEST"


def test_oversized_payload_is_rejected(client):
    payload = make_payload(
        "ocr",
        visual_data={"text": "x" * (2 * 1024 * 1024 + 128), "font_size": 40},
    )
    response = client.post("/api/v1/generate", json=payload)
    assert response.status_code == 413
    assert response.json()["error"]["code"] == "PAYLOAD_TOO_LARGE"


def test_cors_preflight_allows_the_frontend_origin(client):
    response = client.options(
        "/api/v1/generate",
        headers={
            "Origin": "http://localhost:3000",
            "Access-Control-Request-Method": "POST",
        },
    )
    assert response.status_code == 200
    assert response.headers["access-control-allow-origin"] == "http://localhost:3000"


def test_unknown_route_uses_the_error_contract(client):
    response = client.get("/api/v1/does-not-exist")
    assert response.status_code == 404
    assert response.json()["error"]["code"] == "NOT_FOUND"
