import pytest
from fastapi.testclient import TestClient

from app import config, repository
from app.main import app
from app.ollama import (
    OllamaExecutionError,
    OllamaModelNotFound,
    OllamaTimeout,
    OllamaUnavailable,
)
from app.orchestrator import prepare_run
from app.schemas import EvaluationSettings

from fakes import FakeOllama

SETTINGS = {"temperature": 0, "timeout_seconds": 120, "concurrency": 1}


def make_client(fake: FakeOllama) -> TestClient:
    app.state.ollama = fake
    return TestClient(app)


def create_pending_run(challenge) -> dict:
    run, results = prepare_run(
        model="llava:latest",
        model_digest="sha256:llava",
        ollama_version="0.5.0-test",
        settings=EvaluationSettings(),
        raw_challenges=[challenge()],
        max_image_bytes=config.settings.max_image_bytes,
    )
    repository.create_run(run, results)
    return run


def test_health_reports_disconnected_without_raising():
    client = make_client(
        FakeOllama(list_error=OllamaUnavailable("Ollama is not reachable."))
    )
    response = client.get("/api/v1/health")
    assert response.status_code == 200
    payload = response.json()
    assert payload["connected"] is False
    assert payload["status"] == "disconnected"
    assert payload["model_count"] == 0
    assert "not reachable" in payload["detail"]


@pytest.mark.parametrize(
    "error, expected_status",
    [
        (OllamaUnavailable("down"), 503),
        (OllamaTimeout("slow"), 504),
        (OllamaExecutionError("bad response"), 502),
        (OllamaModelNotFound("missing"), 400),
    ],
)
def test_models_maps_ollama_errors_to_http_status(error, expected_status):
    client = make_client(FakeOllama(list_error=error))
    response = client.get("/api/v1/models")
    assert response.status_code == expected_status


@pytest.mark.parametrize(
    "method, path",
    [
        ("get", "/api/v1/evaluations/run_missing"),
        ("get", "/api/v1/evaluations/run_missing/report"),
        ("get", "/api/v1/evaluations/run_missing/results"),
        ("post", "/api/v1/evaluations/run_missing/retry"),
    ],
)
def test_unknown_run_endpoints_return_404(method, path):
    client = make_client(FakeOllama())
    response = getattr(client, method)(path)
    assert response.status_code == 404
    assert "not found" in response.json()["detail"].lower()


def test_empty_challenge_list_is_rejected():
    client = make_client(FakeOllama())
    response = client.post(
        "/api/v1/evaluations",
        json={"model": "llava:latest", "settings": SETTINGS, "challenges": []},
    )
    assert response.status_code == 422


def test_concurrency_greater_than_one_is_rejected(challenge):
    client = make_client(FakeOllama())
    response = client.post(
        "/api/v1/evaluations",
        json={
            "model": "llava:latest",
            "settings": {"temperature": 0, "timeout_seconds": 120, "concurrency": 2},
            "challenges": [challenge()],
        },
    )
    assert response.status_code == 422


def test_bad_model_identifier_is_rejected(challenge):
    client = make_client(FakeOllama())
    response = client.post(
        "/api/v1/evaluations",
        json={
            "model": "bad model!",
            "settings": SETTINGS,
            "challenges": [challenge()],
        },
    )
    assert response.status_code == 422


def test_base_model_name_resolves_to_installed_tag(challenge):
    client = make_client(FakeOllama())
    response = client.post(
        "/api/v1/evaluations",
        json={
            "model": "llava",
            "settings": SETTINGS,
            "challenges": [challenge()],
        },
    )
    assert response.status_code == 202, response.text
    assert response.json()["model"] == "llava:latest"


def test_all_invalid_challenges_produce_a_failed_run(challenge):
    client = make_client(FakeOllama())
    invalid = challenge()
    invalid["answer_type"] = "float"
    invalid["answer"] = "nope"
    response = client.post(
        "/api/v1/evaluations",
        json={
            "model": "llava:latest",
            "settings": SETTINGS,
            "challenges": [invalid],
        },
    )
    assert response.status_code == 202, response.text
    run = client.get(f"/api/v1/evaluations/{response.json()['id']}").json()
    assert run["status"] == "failed"
    assert run["challenge_count"] == 1
    assert run["correct"] == 0
    assert run["execution_failures"] == 1
    assert run["accuracy"] is None

    report = client.get(
        f"/api/v1/evaluations/{response.json()['id']}/report"
    ).json()
    assert report["summary"]["macro_accuracy"] is None
    assert report["summary"]["evaluated"] == 0
    assert len(report["results"]) == 1
    result = report["results"][0]
    assert result["status"] == "infrastructure_failure"
    assert result["failure_kind"] == "input"
    assert "Input failure" in result["failure_reason"]


def test_pending_results_are_hidden_from_results_and_report(challenge):
    client = make_client(FakeOllama())
    run = create_pending_run(challenge)

    results = client.get(f"/api/v1/evaluations/{run['id']}/results").json()
    assert results == {"results": []}

    report = client.get(f"/api/v1/evaluations/{run['id']}/report").json()
    assert report["results"] == []
    assert report["summary"]["evaluated"] == 0
    assert report["status"] == "queued"


def test_retry_returns_400_when_no_failures_remain(challenge):
    client = make_client(FakeOllama())
    response = client.post(
        "/api/v1/evaluations",
        json={
            "model": "llava:latest",
            "settings": SETTINGS,
            "challenges": [challenge()],
        },
    )
    run_id = response.json()["id"]
    assert (
        client.get(f"/api/v1/evaluations/{run_id}").json()["status"] == "completed"
    )
    retry = client.post(f"/api/v1/evaluations/{run_id}/retry")
    assert retry.status_code == 400
    assert "no failed inference" in retry.json()["detail"].lower()


def test_retry_returns_409_while_run_is_active(challenge):
    client = make_client(FakeOllama())
    run = create_pending_run(challenge)
    repository.update_run(run["id"], status="running")
    retry = client.post(f"/api/v1/evaluations/{run['id']}/retry")
    assert retry.status_code == 409


def test_overview_is_empty_before_any_runs():
    client = make_client(FakeOllama())
    overview = client.get("/api/v1/overview").json()
    assert overview["total_runs"] == 0
    assert overview["total_challenges"] == 0
    assert overview["models_evaluated"] == 0
    assert overview["average_score"] is None
    assert overview["recent_runs"] == []


def test_evaluations_endpoint_wraps_the_list(challenge):
    client = make_client(FakeOllama())
    client.post(
        "/api/v1/evaluations",
        json={
            "model": "llava:latest",
            "settings": SETTINGS,
            "challenges": [challenge()],
        },
    )
    payload = client.get("/api/v1/evaluations").json()
    assert "evaluations" in payload
    assert len(payload["evaluations"]) == 1


def test_models_endpoint_exposes_vision_flag_and_source():
    client = make_client(FakeOllama())
    payload = client.get("/api/v1/models").json()
    assert payload["models"][0]["name"] == "llava:latest"
    assert payload["models"][0]["vision_capable"] is True
    assert payload["models"][0]["source"] == "live"
    assert payload["ollama_version"] == "0.5.0-test"


def test_report_and_results_endpoints_are_consistent(challenge):
    client = make_client(FakeOllama())
    response = client.post(
        "/api/v1/evaluations",
        json={
            "model": "llava:latest",
            "settings": SETTINGS,
            "challenges": [challenge()],
        },
    )
    run_id = response.json()["id"]
    report = client.get(f"/api/v1/evaluations/{run_id}/report").json()
    results = client.get(f"/api/v1/evaluations/{run_id}/results").json()["results"]
    assert len(report["results"]) == len(results) == 1
    assert report["results"][0]["challenge_id"] == results[0]["challenge_id"]
