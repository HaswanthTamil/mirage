"""Tests for the downloadable JSON and Markdown report exports."""

from __future__ import annotations

from fastapi.testclient import TestClient

from app.main import app
from app.ollama import OllamaModel
from app.report_export import render_run_markdown
from fakes import FakeOllama

SETTINGS = {"temperature": 0, "timeout_seconds": 120, "concurrency": 1}


def make_client(fake: FakeOllama) -> TestClient:
    app.state.ollama = fake
    return TestClient(app)


def start_evaluation(
    client: TestClient, model: str, challenges: list[dict]
) -> dict:
    response = client.post(
        "/api/v1/evaluations",
        json={"model": model, "settings": SETTINGS, "challenges": challenges},
    )
    assert response.status_code == 202, response.text
    return response.json()["runs"][0]


def test_run_json_download_matches_the_report_endpoint(challenge):
    client = make_client(FakeOllama())
    run = start_evaluation(client, "qwen3-vl:2b", [challenge()])

    report = client.get(f"/api/v1/evaluations/{run['id']}/report").json()
    response = client.get(f"/api/v1/evaluations/{run['id']}/report.json")

    assert response.status_code == 200
    assert response.headers["content-type"].startswith("application/json")
    disposition = response.headers["content-disposition"]
    assert "attachment" in disposition
    assert run["id"] in disposition
    assert disposition.endswith('.json"')
    assert response.json() == report


def test_run_markdown_download_contains_summary_and_challenges(challenge):
    client = make_client(FakeOllama())
    sample = challenge()
    run = start_evaluation(client, "qwen3-vl:2b", [sample])

    response = client.get(f"/api/v1/evaluations/{run['id']}/report.md")

    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/markdown")
    disposition = response.headers["content-disposition"]
    assert "attachment" in disposition
    assert disposition.endswith('.md"')

    body = response.text
    assert "# VisBench evaluation report" in body
    assert "qwen3-vl:2b" in body
    assert run["id"] in body
    assert "Macro accuracy" in body
    assert "Domain accuracy" in body
    assert "Domain x difficulty" in body
    assert sample["question"] in body
    assert sample["answer"] in body


def test_batch_json_and_markdown_downloads(challenge):
    client = make_client(
        FakeOllama(
            models=[
                OllamaModel(name="qwen3-vl:2b", digest="sha256:qwen"),
                OllamaModel(name="moondream:latest", digest="sha256:moon"),
            ]
        )
    )
    response = client.post(
        "/api/v1/evaluations",
        json={
            "models": ["qwen3-vl:2b", "moondream:1.8b"],
            "settings": SETTINGS,
            "challenges": [challenge()],
        },
    )
    assert response.status_code == 202, response.text
    batch = response.json()
    batch_id = batch["id"]

    report = client.get(f"/api/v1/evaluations/batches/{batch_id}/report").json()
    json_response = client.get(
        f"/api/v1/evaluations/batches/{batch_id}/report.json"
    )
    assert json_response.status_code == 200
    assert json_response.json() == report
    assert batch_id in json_response.headers["content-disposition"]

    markdown = client.get(
        f"/api/v1/evaluations/batches/{batch_id}/report.md"
    )
    assert markdown.status_code == 200
    assert batch_id in markdown.headers["content-disposition"]
    body = markdown.text
    assert "# VisBench batch report" in body
    assert "Model comparison" in body
    assert "qwen3-vl:2b" in body
    assert "moondream:latest" in body


def test_export_endpoints_report_missing_ids():
    client = make_client(FakeOllama())

    for path in (
        "/api/v1/evaluations/run_missing/report.json",
        "/api/v1/evaluations/run_missing/report.md",
        "/api/v1/evaluations/batches/batch_missing/report.json",
        "/api/v1/evaluations/batches/batch_missing/report.md",
    ):
        response = client.get(path)
        assert response.status_code == 404, path
        assert "not found" in response.json()["detail"].lower()


def test_markdown_escapes_table_cells_and_chooses_a_safe_fence():
    report = {
        "run_id": "run_edge",
        "model": "model:edge",
        "model_digest": "digest",
        "status": "completed",
        "summary": {},
        "domain_scores": [],
        "difficulty_scores": [],
        "heatmap": [],
        "latency_distribution": [],
        "performance": {},
        "settings": {},
        "results": [
            {
                "challenge_id": "edge",
                "domain": "ocr",
                "difficulty": "easy",
                "question": "What is shown?",
                "expected_answer": "a|b\nc",
                "normalized_answer": "a|b",
                "correct": True,
                "latency_ms": 10,
                "status": "evaluated",
                "model_response": "```\npiped | code\n```",
            }
        ],
    }

    markdown = render_run_markdown(report, generated_at="2026-01-01T00:00:00Z")

    assert "a\\|b<br>c" in markdown
    assert "````text" in markdown
