from fastapi.testclient import TestClient

from app.main import app
from app.ollama import OllamaModel
from fakes import FakeOllama

SETTINGS = {"temperature": 0, "timeout_seconds": 120, "concurrency": 1}
SEED_DRAFT = {
    "domain": "ocr",
    "difficulty": "easy",
    "question": "What is the reference code?",
    "answer": "INV-2841",
    "answer_type": "string",
    "visual_data": {"text": "INV-2841", "font_size": 64},
}


def make_client(fake: FakeOllama) -> TestClient:
    app.state.ollama = fake
    return TestClient(app)


def two_model_client() -> TestClient:
    return make_client(
        FakeOllama(
            models=[
                OllamaModel(name="qwen3-vl:2b", digest="sha256:qwen"),
                OllamaModel(name="moondream:latest", digest="sha256:moon"),
            ]
        )
    )


def test_multi_model_run_creates_one_batch_with_comparable_reports(challenge):
    client = two_model_client()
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
    assert batch["challenges_source"] == "user"
    assert batch["challenge_count"] == 1
    assert len(batch["runs"]) == 2
    assert {run["model"] for run in batch["runs"]} == {
        "qwen3-vl:2b",
        "moondream:latest",
    }

    batch_id = batch["id"]
    detail = client.get(f"/api/v1/evaluations/batches/{batch_id}").json()
    assert detail["status"] == "completed"
    assert len(detail["runs"]) == 2

    report = client.get(f"/api/v1/evaluations/batches/{batch_id}/report").json()
    assert report["batch"]["id"] == batch_id
    assert len(report["reports"]) == 2
    assert {item["model"] for item in report["reports"]} == {
        "qwen3-vl:2b",
        "moondream:latest",
    }
    assert report["reports"][0]["summary"]["macro_accuracy"] == 100.0
    assert (
        report["reports"][0]["benchmark_fingerprint"]
        == report["reports"][1]["benchmark_fingerprint"]
    )


def test_duplicate_catalog_spellings_collapse_to_one_run(challenge):
    client = two_model_client()
    response = client.post(
        "/api/v1/evaluations",
        json={
            "models": ["qwen3-vl:2b", "qwen3-vl"],
            "settings": SETTINGS,
            "challenges": [challenge()],
        },
    )
    assert response.status_code == 202, response.text
    assert len(response.json()["runs"]) == 1


def test_missing_challenges_render_stored_seeds_on_demand():
    client = make_client(FakeOllama())
    response = client.post(
        "/api/v1/evaluations",
        json={
            "models": ["qwen3-vl:2b"],
            "settings": SETTINGS,
            "challenge_count": 3,
        },
    )
    assert response.status_code == 202, response.text
    batch = response.json()
    assert batch["challenges_source"] == "generated"
    assert batch["challenge_count"] == 3

    run = batch["runs"][0]
    assert run["challenge_count"] == 3
    completed = client.get(f"/api/v1/evaluations/{run['id']}").json()
    assert completed["status"] == "completed"
    report = client.get(f"/api/v1/evaluations/{run['id']}/report").json()
    assert len(report["results"]) == 3
    assert all(result["image_preview"].startswith("data:image/png;base64,") for result in report["results"])


def test_seed_endpoints_store_generator_drafts_and_feed_runs():
    client = make_client(FakeOllama())
    defaults = client.get("/api/v1/challenges/seeds").json()
    assert defaults["count"] == 10

    reset = client.delete("/api/v1/challenges/seeds")
    assert reset.status_code == 200

    seeded = client.post(
        "/api/v1/challenges/seed", json={"challenges": [SEED_DRAFT], "replace": True}
    )
    assert seeded.status_code == 201, seeded.text
    assert seeded.json()["count"] == 1

    seeds = client.get("/api/v1/challenges/seeds").json()
    assert seeds["count"] == 1
    assert seeds["seeds"][0]["question"] == SEED_DRAFT["question"]
    assert seeds["seeds"][0]["visual_data"] == SEED_DRAFT["visual_data"]

    response = client.post(
        "/api/v1/evaluations",
        json={
            "models": ["qwen3-vl:2b"],
            "settings": SETTINGS,
            "challenge_count": 1,
        },
    )
    assert response.status_code == 202, response.text
    assert response.json()["challenges_source"] == "generated"
    run_id = response.json()["runs"][0]["id"]
    report = client.get(f"/api/v1/evaluations/{run_id}/report").json()
    assert report["results"][0]["question"] == SEED_DRAFT["question"]


def test_generate_endpoint_returns_a_standardized_challenge():
    client = make_client(FakeOllama())
    response = client.post("/api/v1/challenges/generate", json=SEED_DRAFT)
    assert response.status_code == 200, response.text
    challenge = response.json()
    assert challenge["question"] == SEED_DRAFT["question"]
    assert challenge["answer"] == SEED_DRAFT["answer"]
    assert challenge["image"]["width"] == 1024
    assert challenge["image"]["height"] == 1024
    assert challenge["image"]["color_mode"] == "RGB"


def test_generate_endpoint_rejects_invalid_drafts():
    client = make_client(FakeOllama())
    response = client.post(
        "/api/v1/challenges/generate",
        json={**SEED_DRAFT, "domain": "not_a_domain"},
    )
    assert response.status_code == 422


def test_unknown_batch_endpoints_return_404():
    client = make_client(FakeOllama())
    assert client.get("/api/v1/evaluations/batches/batch_missing").status_code == 404
    assert (
        client.get("/api/v1/evaluations/batches/batch_missing/report").status_code
        == 404
    )
