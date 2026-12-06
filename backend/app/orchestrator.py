"""Run preparation and sequential background execution."""

from __future__ import annotations

import asyncio
import json
import logging
import uuid
from datetime import datetime
from typing import Any

from . import repository
from .aggregation import aggregate_results, derive_status
from .constants import DIFFICULTIES, DOMAINS
from .normalization import normalize_response
from .ollama import OllamaClient, OllamaError
from .schemas import (
    EvaluationSettings,
    compute_benchmark_fingerprint,
    compute_settings_fingerprint,
    validate_challenge,
)
from .scoring import score_answer
from .utils import utc_now, utc_now_iso

logger = logging.getLogger(__name__)

_active_runs: set[str] = set()


def _invalid_metadata(raw: Any) -> dict[str, str]:
    if not isinstance(raw, dict):
        return {
            "domain": "unknown",
            "difficulty": "unknown",
            "question": "Invalid challenge",
        }
    domain = raw.get("domain")
    difficulty = raw.get("difficulty")
    question = raw.get("question")
    return {
        "domain": domain if domain in DOMAINS else "unknown",
        "difficulty": difficulty if difficulty in DIFFICULTIES else "unknown",
        "question": question.strip()[:2000]
        if isinstance(question, str) and question.strip()
        else "Invalid challenge",
    }


def prepare_run(
    *,
    model: str,
    model_digest: str | None,
    ollama_version: str | None,
    settings: EvaluationSettings,
    raw_challenges: list[Any],
    max_image_bytes: int,
    batch_id: str | None = None,
) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    now = utc_now_iso()
    run_id = f"run_{uuid.uuid4().hex[:12]}"
    validations = [
        validate_challenge(raw, index, max_image_bytes)
        for index, raw in enumerate(raw_challenges)
    ]
    benchmark_fingerprint = compute_benchmark_fingerprint(
        [validation.fingerprint for validation in validations]
    )
    settings_fingerprint = compute_settings_fingerprint(settings)

    results: list[dict[str, Any]] = []
    invalid_count = 0
    for index, (raw, validation) in enumerate(zip(raw_challenges, validations)):
        if validation.challenge is None:
            invalid_count += 1
            metadata = _invalid_metadata(raw)
            results.append(
                {
                    "run_id": run_id,
                    "challenge_index": index,
                    "challenge_id": f"CH-{index + 1:03d}",
                    "challenge_fingerprint": validation.fingerprint,
                    "domain": metadata["domain"],
                    "difficulty": metadata["difficulty"],
                    "question": metadata["question"],
                    "expected_answer_json": "null",
                    "answer_type": "unknown",
                    "status": "infrastructure_failure",
                    "failure_kind": "input",
                    "failure_reason": f"Input failure: {validation.error}",
                    "inference_metadata_json": "{}",
                    "attempts_json": "[]",
                    "created_at": now,
                    "updated_at": now,
                }
            )
            continue
        challenge = validation.challenge
        results.append(
            {
                "run_id": run_id,
                "challenge_index": index,
                "challenge_id": challenge.challenge_id,
                "challenge_fingerprint": challenge.fingerprint,
                "domain": challenge.domain,
                "difficulty": challenge.difficulty,
                "question": challenge.question,
                "expected_answer_json": json.dumps(challenge.answer),
                "answer_type": challenge.answer_type,
                "image_data": challenge.image_data,
                "image_format": challenge.image_format,
                "image_width": challenge.image_width,
                "image_height": challenge.image_height,
                "image_color_mode": challenge.image_color_mode,
                "image_dpi": challenge.image_dpi,
                "status": "pending",
                "failure_kind": None,
                "failure_reason": None,
                "inference_metadata_json": "{}",
                "attempts_json": "[]",
                "created_at": now,
                "updated_at": now,
            }
        )

    run = {
        "id": run_id,
        "batch_id": batch_id,
        "model": model,
        "model_digest": model_digest,
        "ollama_version": ollama_version,
        "status": "queued",
        "settings_json": json.dumps(settings.model_dump(), sort_keys=True),
        "benchmark_fingerprint": benchmark_fingerprint,
        "settings_fingerprint": settings_fingerprint,
        "total_challenges": len(raw_challenges),
        "completed": invalid_count,
        "evaluated": 0,
        "correct": 0,
        "incorrect": 0,
        "infrastructure_failures": invalid_count,
        "domains_covered": 0,
        "macro_accuracy": None,
        "micro_accuracy": None,
        "average_latency_ms": None,
        "error_message": None,
        "created_at": now,
        "started_at": None,
        "finished_at": None,
        "duration_ms": None,
        "execution_mode": "live",
    }
    return run, results


def _aggregate_fields(aggregation: dict[str, Any]) -> dict[str, Any]:
    return {
        "completed": aggregation["completed"],
        "evaluated": aggregation["evaluated"],
        "correct": aggregation["correct"],
        "incorrect": aggregation["incorrect"],
        "infrastructure_failures": aggregation["infrastructure_failures"],
        "domains_covered": aggregation["domains_covered"],
        "macro_accuracy": aggregation["macro_accuracy"],
        "micro_accuracy": aggregation["micro_accuracy"],
        "average_latency_ms": aggregation["latency_stats"]["average_latency_ms"],
    }


def _refresh_run(run_id: str) -> dict[str, Any]:
    results = repository.get_results(run_id)
    aggregation = aggregate_results(results)
    fields = _aggregate_fields(aggregation)
    repository.update_run(run_id, **fields)
    return aggregation


def _finalize_run(run_id: str) -> None:
    run = repository.get_run(run_id)
    if run is None:
        return
    results = repository.get_results(run_id)
    aggregation = aggregate_results(results)
    status = derive_status(run["total_challenges"], results)
    if status == "running":
        status = "partial"
    finished = utc_now()
    started = run.get("started_at") or run.get("created_at")
    duration_ms = None
    if started:
        try:
            started_at = datetime.fromisoformat(started)
            duration_ms = max(0, int((finished - started_at).total_seconds() * 1000))
        except ValueError:
            duration_ms = None
    repository.update_run(
        run_id,
        status=status,
        finished_at=finished.isoformat(),
        duration_ms=duration_ms,
        **_aggregate_fields(aggregation),
    )


def reconcile_orphaned_runs() -> int:
    """Mark runs left queued/running by a previous process as interrupted.

    Background tasks do not survive a backend restart, so a run still marked
    queued or running at startup can never make progress. Resolve its pending
    results and roll up the aggregates so the report does not show a phantom
    in-progress evaluation forever.
    """

    orphaned = repository.list_unfinished_runs()
    reason = "Run was interrupted by a backend restart."
    for run in orphaned:
        _abort_pending(run["id"], reason)
        _finalize_run(run["id"])
        repository.update_run(run["id"], error_message=reason)
    return len(orphaned)


def _abort_pending(run_id: str, reason: str) -> None:
    for result in repository.get_pending_results(run_id):
        attempts = result.get("attempts", [])
        attempts.append(
            {
                "attempt": len(attempts) + 1,
                "at": utc_now_iso(),
                "status": "error",
                "error": reason,
            }
        )
        repository.update_result(
            run_id,
            result["challenge_index"],
            status="infrastructure_failure",
            failure_kind="infrastructure",
            failure_reason=reason,
            attempts_json=json.dumps(attempts),
            updated_at=utc_now_iso(),
        )


async def _execute_one(
    run_id: str,
    run: dict[str, Any],
    result: dict[str, Any],
    client: OllamaClient,
) -> None:
    settings = run.get("settings") or {}
    attempts = list(result.get("attempts") or [])
    attempt_number = len(attempts) + 1
    attempt: dict[str, Any] = {
        "attempt": attempt_number,
        "at": utc_now_iso(),
        "status": "error",
    }
    try:
        response = await client.chat(
            model=run["model"],
            image_base64=result["image_data"],
            question=result["question"],
            temperature=float(settings.get("temperature", 0)),
            timeout_seconds=float(settings.get("timeout_seconds", 120)),
        )
    except OllamaError as exc:
        attempt["error"] = str(exc)
        attempts.append(attempt)
        metadata = {"attempts": attempt_number}
        repository.update_result(
            run_id,
            result["challenge_index"],
            status="infrastructure_failure",
            failure_kind="inference",
            failure_reason=str(exc),
            inference_metadata_json=json.dumps(metadata),
            attempts_json=json.dumps(attempts),
            updated_at=utc_now_iso(),
        )
        return
    except Exception:
        logger.exception(
            "Unexpected inference error for run %s challenge %s",
            run_id,
            result["challenge_index"],
        )
        attempt["error"] = "Unexpected inference error."
        attempts.append(attempt)
        repository.update_result(
            run_id,
            result["challenge_index"],
            status="infrastructure_failure",
            failure_kind="inference",
            failure_reason="Unexpected inference error.",
            inference_metadata_json=json.dumps({"attempts": attempt_number}),
            attempts_json=json.dumps(attempts),
            updated_at=utc_now_iso(),
        )
        return

    normalized = normalize_response(response.content, result["answer_type"])
    scored = score_answer(
        result["expected_answer"], result["answer_type"], normalized
    )
    if normalized.status == "ok":
        status = "evaluated"
        failure_kind = None
        failure_reason = None
    else:
        status = "model_answer_failure"
        failure_kind = "model_answer"
        failure_reason = normalized.detail or "Model answer could not be scored."

    attempt.update(
        {
            "status": "success",
            "latency_ms": response.latency_ms,
            "total_duration_ms": response.metadata.get("total_duration_ms"),
            "generated_tokens": response.metadata.get("generated_tokens"),
        }
    )
    attempts.append(attempt)
    metadata = dict(response.metadata)
    metadata["attempts"] = attempt_number

    repository.update_result(
        run_id,
        result["challenge_index"],
        model_response=response.content,
        normalized_answer=scored.normalized_answer,
        normalized_status=normalized.status,
        correct=int(scored.correct),
        score=scored.score,
        latency_ms=int(round(response.latency_ms)),
        status=status,
        failure_kind=failure_kind,
        failure_reason=failure_reason,
        inference_metadata_json=json.dumps(metadata),
        attempts_json=json.dumps(attempts),
        updated_at=utc_now_iso(),
    )


async def execute_run(
    run_id: str, client: OllamaClient, *, retry_only: bool = False
) -> None:
    if run_id in _active_runs:
        return
    _active_runs.add(run_id)
    try:
        run = repository.get_run(run_id)
        if run is None:
            return
        repository.update_run(
            run_id,
            status="running",
            started_at=run.get("started_at") or utc_now_iso(),
            finished_at=None,
            error_message=None,
        )
        run = repository.get_run(run_id)
        if run is None:
            return
        results = (
            repository.get_retryable_results(run_id)
            if retry_only
            else repository.get_pending_results(run_id)
        )
        for result in results:
            await _execute_one(run_id, run, result, client)
            _refresh_run(run_id)
        _finalize_run(run_id)
    except asyncio.CancelledError:
        _abort_pending(run_id, "Run was interrupted before completion.")
        _finalize_run(run_id)
        raise
    except Exception:
        logger.exception("Evaluation run %s aborted unexpectedly", run_id)
        _abort_pending(run_id, "Run aborted before inference completed.")
        _finalize_run(run_id)
        repository.update_run(
            run_id, error_message="Evaluation run aborted unexpectedly."
        )
    finally:
        _active_runs.discard(run_id)
