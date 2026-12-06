import asyncio

import pytest

import app.orchestrator as orchestrator
from app import config, repository
from app.ollama import OllamaModel
from app.orchestrator import _active_runs, execute_run, prepare_run
from app.schemas import EvaluationSettings

from fakes import FakeOllama

SETTINGS = EvaluationSettings(temperature=0, timeout_seconds=120, concurrency=1)


def prepare(challenges, settings=SETTINGS):
    return prepare_run(
        model="llava:latest",
        model_digest="sha256:llava",
        ollama_version="0.5.0-test",
        settings=settings,
        raw_challenges=challenges,
        max_image_bytes=config.settings.max_image_bytes,
    )


def run_sync(coro):
    return asyncio.run(coro)


def test_prepare_run_records_invalid_challenges_instead_of_dropping_them(challenge):
    invalid = {
        "domain": "ocr",
        "difficulty": "easy",
        "question": "Broken challenge",
    }
    run, results = prepare([challenge(seed=0), invalid])

    assert run["status"] == "queued"
    assert run["total_challenges"] == 2
    assert run["completed"] == 1
    assert run["evaluated"] == 0
    assert run["infrastructure_failures"] == 1
    assert len(run["benchmark_fingerprint"]) == 64
    assert len(run["settings_fingerprint"]) == 64

    assert results[0]["status"] == "pending"
    assert results[0]["challenge_index"] == 0
    assert results[1]["status"] == "infrastructure_failure"
    assert results[1]["failure_kind"] == "input"
    assert results[1]["domain"] == "ocr"
    assert "Input failure" in results[1]["failure_reason"]
    assert results[1]["created_at"] == results[1]["updated_at"]


def test_prepare_run_benchmark_fingerprint_is_order_insensitive(challenge):
    first, _ = prepare([challenge(seed=0), challenge(seed=1, domain="ocr")])
    second, _ = prepare([challenge(seed=1, domain="ocr"), challenge(seed=0)])
    assert first["benchmark_fingerprint"] == second["benchmark_fingerprint"]


def test_prepare_run_settings_fingerprint_tracks_temperature(challenge):
    cold, _ = prepare([challenge()])
    warm, _ = prepare(
        [challenge()],
        settings=EvaluationSettings(
            temperature=0.5, timeout_seconds=120, concurrency=1
        ),
    )
    assert cold["settings_fingerprint"] != warm["settings_fingerprint"]


def test_execute_run_completes_successfully(challenge):
    run, results = prepare([challenge()])
    repository.create_run(run, results)
    fake = FakeOllama()

    run_sync(execute_run(run["id"], fake))

    stored = repository.get_run(run["id"])
    assert stored is not None
    assert stored["status"] == "completed"
    assert stored["evaluated"] == 1
    assert stored["correct"] == 1
    assert stored["incorrect"] == 0
    assert stored["macro_accuracy"] == 100.0
    assert stored["micro_accuracy"] == 100.0
    assert stored["finished_at"] is not None
    assert stored["duration_ms"] is not None

    result = repository.get_results(run["id"])[0]
    assert result["status"] == "evaluated"
    assert result["normalized_answer"] == "electronics"
    assert result["model_response"] == "Electronics"
    assert result["correct"] is True
    assert result["score"] == 1
    assert result["inference_metadata"]["prompt_tokens"] == 42
    assert len(result["attempts"]) == 1
    assert result["attempts"][0]["status"] == "success"
    assert len(fake.calls) == 1


def test_execute_run_records_inference_failure_then_retry_succeeds(challenge):
    run, results = prepare([challenge()])
    repository.create_run(run, results)
    fake = FakeOllama(failures=1)

    run_sync(execute_run(run["id"], fake))
    failed = repository.get_run(run["id"])
    assert failed is not None
    assert failed["status"] == "failed"
    assert failed["infrastructure_failures"] == 1
    assert failed["evaluated"] == 0
    failed_result = repository.get_results(run["id"])[0]
    assert failed_result["status"] == "infrastructure_failure"
    assert failed_result["failure_kind"] == "inference"
    assert len(failed_result["attempts"]) == 1

    run_sync(execute_run(run["id"], fake, retry_only=True))
    completed = repository.get_run(run["id"])
    assert completed is not None
    assert completed["status"] == "completed"
    assert completed["correct"] == 1
    retried = repository.get_results(run["id"])[0]
    assert retried["status"] == "evaluated"
    assert len(retried["attempts"]) == 2
    assert retried["attempts"][0]["status"] == "error"
    assert retried["attempts"][1]["status"] == "success"


def test_execute_run_counts_unscorable_model_answer_as_incorrect(challenge):
    run, results = prepare([challenge()])
    repository.create_run(run, results)
    fake = FakeOllama(answer_fn=lambda model, question: "I cannot answer that.")

    run_sync(execute_run(run["id"], fake))

    stored = repository.get_run(run["id"])
    assert stored is not None
    assert stored["status"] == "completed"
    assert stored["evaluated"] == 1
    assert stored["incorrect"] == 1
    assert stored["correct"] == 0
    assert stored["micro_accuracy"] == 0.0

    result = repository.get_results(run["id"])[0]
    assert result["status"] == "model_answer_failure"
    assert result["failure_kind"] == "model_answer"
    assert result["correct"] is False
    assert result["score"] == 0


def test_execute_run_scores_integer_answers(challenge):
    run, results = prepare(
        [
            challenge(
                question="How many triangles are present?",
                answer=6,
                answer_type="integer",
                domain="pattern_recognition",
            )
        ]
    )
    repository.create_run(run, results)
    fake = FakeOllama(answer_fn=lambda model, question: "There are 6 triangles.")

    run_sync(execute_run(run["id"], fake))

    stored = repository.get_run(run["id"])
    assert stored is not None
    assert stored["status"] == "completed"
    assert stored["correct"] == 1
    result = repository.get_results(run["id"])[0]
    assert result["normalized_answer"] == "6"


def test_reconcile_orphaned_runs_resolves_interrupted_work(challenge):
    run, results = prepare([challenge()])
    repository.create_run(run, results)
    # Simulate a process that died while the run was in flight.
    repository.update_run(
        run["id"],
        status="running",
        started_at="2026-01-01T00:00:00+00:00",
    )

    assert orchestrator.reconcile_orphaned_runs() == 1

    stored = repository.get_run(run["id"])
    assert stored is not None
    assert stored["status"] == "failed"
    assert stored["finished_at"] is not None
    assert stored["error_message"] == (
        "Run was interrupted by a backend restart."
    )
    stored_results = repository.get_results(run["id"])
    assert len(stored_results) == 1
    assert stored_results[0]["status"] == "infrastructure_failure"
    assert stored_results[0]["failure_kind"] == "infrastructure"
    assert "backend restart" in stored_results[0]["failure_reason"]


def test_execute_run_ignores_missing_runs():
    run_sync(execute_run("run_missing", FakeOllama()))


def test_execute_run_does_not_start_an_already_active_run(challenge):
    run, results = prepare([challenge()])
    repository.create_run(run, results)
    fake = FakeOllama()
    _active_runs.add(run["id"])
    try:
        run_sync(execute_run(run["id"], fake))
    finally:
        _active_runs.discard(run["id"])

    stored = repository.get_run(run["id"])
    assert stored is not None
    assert stored["status"] == "queued"
    assert fake.calls == []


def test_execute_run_retry_only_skips_already_evaluated_results(challenge):
    run, results = prepare([challenge()])
    repository.create_run(run, results)
    fake = FakeOllama()

    run_sync(execute_run(run["id"], fake))
    assert len(fake.calls) == 1

    run_sync(execute_run(run["id"], fake, retry_only=True))
    assert len(fake.calls) == 1
    stored = repository.get_run(run["id"])
    assert stored is not None
    assert stored["status"] == "completed"


def test_cancellation_aborts_pending_results(challenge, monkeypatch):
    run, results = prepare([challenge()])
    repository.create_run(run, results)

    async def cancelled(*args, **kwargs):
        raise asyncio.CancelledError()

    monkeypatch.setattr(orchestrator, "_execute_one", cancelled)
    with pytest.raises(asyncio.CancelledError):
        run_sync(execute_run(run["id"], FakeOllama()))

    stored = repository.get_run(run["id"])
    assert stored is not None
    assert stored["status"] == "failed"
    result = repository.get_results(run["id"])[0]
    assert result["status"] == "infrastructure_failure"
    assert result["failure_kind"] == "infrastructure"
    assert "interrupted" in result["failure_reason"].lower()
    assert len(result["attempts"]) == 1


def test_unexpected_execution_error_is_recorded(challenge, monkeypatch):
    run, results = prepare([challenge()])
    repository.create_run(run, results)

    async def boom(*args, **kwargs):
        raise RuntimeError("kaboom")

    monkeypatch.setattr(orchestrator, "_execute_one", boom)
    run_sync(execute_run(run["id"], FakeOllama()))

    stored = repository.get_run(run["id"])
    assert stored is not None
    assert stored["status"] == "failed"
    assert stored["error_message"] == "Evaluation run aborted unexpectedly."
    result = repository.get_results(run["id"])[0]
    assert result["status"] == "infrastructure_failure"
    assert result["failure_kind"] == "infrastructure"


def test_unexpected_client_exception_becomes_inference_failure(challenge):
    class ExplodingClient(FakeOllama):
        async def chat(self, **kwargs):
            raise RuntimeError("client exploded")

    run, results = prepare([challenge()])
    repository.create_run(run, results)
    run_sync(execute_run(run["id"], ExplodingClient()))

    stored = repository.get_run(run["id"])
    assert stored is not None
    assert stored["status"] == "failed"
    result = repository.get_results(run["id"])[0]
    assert result["status"] == "infrastructure_failure"
    assert result["failure_kind"] == "inference"
    assert result["failure_reason"] == "Unexpected inference error."
