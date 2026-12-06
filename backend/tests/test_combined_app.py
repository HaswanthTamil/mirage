"""Integration tests for the combined Engine 1 + Engine 2 application."""

from __future__ import annotations

from fastapi.testclient import TestClient

from app.main import app
from fakes import FakeOllama

SETTINGS = {"temperature": 0, "timeout_seconds": 120, "concurrency": 1}


def _client() -> TestClient:
    app.state.ollama = FakeOllama()
    return TestClient(app)


def test_combined_app_exposes_evaluation_health_and_generator_domains():
    client = _client()

    health = client.get("/api/v1/health")
    assert health.status_code == 200
    assert health.json()["connected"] is True
    assert health.json()["model_count"] == 1

    domains = client.get("/api/v1/domains")
    assert domains.status_code == 200
    assert [item["id"] for item in domains.json()["domains"]] == [
        "chart_reasoning",
        "ocr",
        "object_recognition",
        "spatial_reasoning",
        "pattern_recognition",
    ]


def test_combined_app_keeps_engine_specific_validation_status_codes():
    client = _client()

    generator = client.post(
        "/api/v1/generate",
        json={
            "domain": "ocr",
            "difficulty": "impossible",
            "visual_data": {"text": "HELLO"},
            "question": "What does it say?",
            "answer": "HELLO",
            "answer_type": "string",
        },
    )
    assert generator.status_code == 400
    assert generator.json()["error"]["code"] == "INVALID_REQUEST"

    evaluation = client.post(
        "/api/v1/evaluations",
        json={
            "model": "qwen3-vl:2b",
            "settings": {**SETTINGS, "concurrency": 2},
            "challenges": [],
        },
    )
    assert evaluation.status_code == 422


def test_unhandled_errors_return_json_500_with_cors(monkeypatch):
    from app import repository

    def boom(*args, **kwargs):
        raise RuntimeError("simulated database failure")

    monkeypatch.setattr(repository, "list_runs", boom)
    app.state.ollama = FakeOllama()
    client = TestClient(app, raise_server_exceptions=False)

    response = client.get(
        "/api/v1/evaluations",
        headers={"Origin": "http://localhost:3000"},
    )

    assert response.status_code == 500
    assert response.json() == {"detail": "Internal server error."}
    assert (
        response.headers["access-control-allow-origin"]
        == "http://localhost:3000"
    )


def test_combined_app_generates_a_challenge():
    client = _client()
    response = client.post(
        "/api/v1/generate",
        json={
            "domain": "ocr",
            "difficulty": "easy",
            "visual_data": {"text": "COMBINED", "font_size": 48},
            "question": "What text is shown?",
            "answer": "COMBINED",
            "answer_type": "string",
        },
    )
    assert response.status_code == 200, response.text
    payload = response.json()
    assert payload["domain"] == "ocr"
    assert payload["image"]["width"] == 1024
    assert payload["image"]["dpi"] == 96
