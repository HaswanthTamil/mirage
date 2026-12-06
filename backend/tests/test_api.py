from fastapi.testclient import TestClient

from app.main import app
from app.ollama import OllamaModel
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
    payload = response.json()
    assert payload["runs"], payload
    return payload["runs"][0]


def test_health_and_models():
    fake = FakeOllama(
        models=[
            OllamaModel(name="qwen3-vl:2b", digest="sha256:one"),
            OllamaModel(name="moondream:latest", digest="sha256:two"),
        ]
    )
    client = make_client(fake)
    health = client.get("/api/v1/health").json()
    assert health["connected"] is True
    assert health["model_count"] == 2

    payload = client.get("/api/v1/models").json()
    models = payload["models"]
    assert [model["name"] for model in models] == [
        "qwen3-vl:2b",
        "moondream:1.8b",
        "granite3.2-vision:2b",
    ]
    assert [model["installed"] for model in models] == [True, True, False]
    assert all(model["vision_capable"] for model in models)
    assert [model["recommended_timeout_seconds"] for model in models] == [
        120,
        120,
        360,
    ]
    assert models[0]["source"] == "catalog"
    assert payload["ollama_connected"] is True


def test_complete_evaluation_flow(challenge):
    fake = FakeOllama()
    client = make_client(fake)
    run = start_evaluation(client, "qwen3-vl:2b", [challenge()])
    assert run["status"] == "queued"

    status = client.get(f"/api/v1/evaluations/{run['id']}").json()
    assert status["status"] == "completed"
    assert status["correct"] == 1
    assert status["incorrect"] == 0
    assert status["execution_failures"] == 0
    assert status["completed_challenges"] == 1
    assert status["remaining_challenges"] == 0

    report_response = client.get(f"/api/v1/evaluations/{run['id']}/report")
    assert report_response.status_code == 200
    report = report_response.json()
    assert report["is_demo"] is False
    assert report["summary"]["macro_accuracy"] == 100.0
    assert report["summary"]["micro_accuracy"] == 100.0
    assert report["summary"]["domains_covered"] == 1
    assert report["domain_scores"][0]["label"] == "chart_reasoning"
    assert report["difficulty_scores"][1]["label"] == "medium"
    result = report["results"][0]
    assert result["normalized_answer"] == "electronics"
    assert result["status"] == "evaluated"
    assert result["image_preview"].startswith("data:image/png;base64,")
    assert result["inference_metadata"]["prompt_tokens"] == 42


def test_invalid_challenge_is_reported_and_run_is_partial(challenge):
    fake = FakeOllama()
    client = make_client(fake)
    valid = challenge()
    invalid = challenge(answer="three", answer_type="integer", seed=1)
    run = start_evaluation(client, "qwen3-vl:2b", [valid, invalid])

    status = client.get(f"/api/v1/evaluations/{run['id']}").json()
    assert status["status"] == "partial"
    assert status["challenge_count"] == 2
    assert status["correct"] == 1
    assert status["execution_failures"] == 1

    results = client.get(f"/api/v1/evaluations/{run['id']}/results").json()[
        "results"
    ]
    assert len(results) == 2
    invalid_result = next(
        result for result in results if result["status"] == "infrastructure_failure"
    )
    assert "Input failure" in invalid_result["failure_reason"]
    assert invalid_result["failure_kind"] == "input"


def test_retry_failed_inference_preserves_attempt_history(challenge):
    fake = FakeOllama(failures=1)
    client = make_client(fake)
    run = start_evaluation(client, "qwen3-vl:2b", [challenge()])

    failed = client.get(f"/api/v1/evaluations/{run['id']}").json()
    assert failed["status"] == "failed"
    assert failed["execution_failures"] == 1

    retry = client.post(f"/api/v1/evaluations/{run['id']}/retry")
    assert retry.status_code == 202, retry.text

    completed = client.get(f"/api/v1/evaluations/{run['id']}").json()
    assert completed["status"] == "completed"
    assert completed["correct"] == 1
    report = client.get(f"/api/v1/evaluations/{run['id']}/report").json()
    result = report["results"][0]
    assert result["attempts"] == 2
    assert result["inference_metadata"]["attempts"] == 2

    no_more = client.post(f"/api/v1/evaluations/{run['id']}/retry")
    assert no_more.status_code == 400


def test_comparison_and_overview(challenge):
    fake = FakeOllama(
        models=[
            OllamaModel(name="qwen3-vl:2b", digest="sha256:qwen"),
            OllamaModel(name="moondream:latest", digest="sha256:moon"),
        ],
        answer_fn=lambda model, question: (
            "Electronics" if model.startswith("qwen3-vl") else "Furniture"
        ),
    )
    client = make_client(fake)
    challenges = [challenge()]
    first = start_evaluation(client, "qwen3-vl:2b", challenges)
    second = start_evaluation(client, "moondream:1.8b", challenges)

    first_report = client.get(f"/api/v1/evaluations/{first['id']}/report").json()
    second_report = client.get(f"/api/v1/evaluations/{second['id']}/report").json()
    assert first_report["summary"]["macro_accuracy"] == 100.0
    assert second_report["summary"]["macro_accuracy"] == 0.0
    assert (
        first_report["benchmark_fingerprint"]
        == second_report["benchmark_fingerprint"]
    )

    comparison = client.get("/api/v1/evaluations/compare").json()
    assert comparison["is_demo"] is False
    assert len(comparison["runs"]) == 2
    assert len(comparison["disagreements"]) == 1
    disagreement = comparison["disagreements"][0]
    assert disagreement["expected_answer"] == "Electronics"
    assert {disagreement["model_a_correct"], disagreement["model_b_correct"]} == {
        True,
        False,
    }
    assert (
        comparison["runs"][0]["benchmark_fingerprint"]
        == comparison["runs"][1]["benchmark_fingerprint"]
    )

    overview = client.get("/api/v1/overview").json()
    assert overview["total_runs"] == 2
    assert overview["models_evaluated"] == 2
    assert overview["average_score"] == 50.0
    assert overview["domain_scores"][0]["value"] == 50.0


def test_unknown_model_is_rejected(challenge):
    fake = FakeOllama(
        models=[OllamaModel(name="llama3:8b", digest="sha256:text")]
    )
    client = make_client(fake)
    response = client.post(
        "/api/v1/evaluations",
        json={
            "model": "llama3:8b",
            "settings": SETTINGS,
            "challenges": [challenge()],
        },
    )
    assert response.status_code == 400
    assert "catalog" in response.json()["detail"].lower()


def test_missing_model_is_rejected(challenge):
    fake = FakeOllama()
    client = make_client(fake)
    response = client.post(
        "/api/v1/evaluations",
        json={
            "model": "missing:latest",
            "settings": SETTINGS,
            "challenges": [challenge()],
        },
    )
    assert response.status_code == 400
    assert "catalog" in response.json()["detail"].lower()


def test_catalog_model_that_is_not_installed_is_rejected(challenge):
    client = make_client(FakeOllama())
    response = client.post(
        "/api/v1/evaluations",
        json={
            "model": "granite3.2-vision:2b",
            "settings": SETTINGS,
            "challenges": [challenge()],
        },
    )
    assert response.status_code == 400
    assert "not installed" in response.json()["detail"].lower()
