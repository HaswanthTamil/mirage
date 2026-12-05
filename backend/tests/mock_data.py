"""Reusable, fully-populated mock records for engine tests.

These mirror the dictionaries produced by ``repository._row_to_run`` and
``repository._row_to_result`` so tests can exercise reporting, persistence, and
orchestration without touching a live model or the network.
"""

from __future__ import annotations

import json
from typing import Any

BASE_TIME = "2026-01-01T12:00:00+00:00"
FINISHED_TIME = "2026-01-01T12:00:02+00:00"
BENCHMARK_FINGERPRINT = "a" * 64
SETTINGS_FINGERPRINT = "b" * 64
DEFAULT_SETTINGS = {"temperature": 0, "timeout_seconds": 120, "concurrency": 1}

# 1x1 transparent PNG, useful for persistence tests that never decode pixels.
TINY_PNG_BASE64 = (
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk"
    "+A8AAQUBAScY42YAAAAASUVORK5CYII="
)


def make_run(run_id: str = "run_test0001", **overrides: Any) -> dict[str, Any]:
    """Build a run record shaped like a decoded SQLite row."""
    run: dict[str, Any] = {
        "id": run_id,
        "model": "llava:latest",
        "model_digest": "sha256:llava",
        "ollama_version": "0.5.0-test",
        "status": "completed",
        "settings": dict(DEFAULT_SETTINGS),
        "settings_json": json.dumps(DEFAULT_SETTINGS),
        "benchmark_fingerprint": BENCHMARK_FINGERPRINT,
        "settings_fingerprint": SETTINGS_FINGERPRINT,
        "total_challenges": 2,
        "completed": 2,
        "evaluated": 2,
        "correct": 1,
        "incorrect": 1,
        "infrastructure_failures": 0,
        "domains_covered": 1,
        "macro_accuracy": 50.0,
        "micro_accuracy": 50.0,
        "average_latency_ms": 1000.0,
        "error_message": None,
        "created_at": BASE_TIME,
        "started_at": BASE_TIME,
        "finished_at": FINISHED_TIME,
        "duration_ms": 2000,
        "execution_mode": "live",
    }
    run.update(overrides)
    if "settings" in overrides and "settings_json" not in overrides:
        run["settings_json"] = json.dumps(overrides["settings"])
    return run


def make_result(index: int = 0, **overrides: Any) -> dict[str, Any]:
    """Build a result record shaped like a decoded SQLite row."""
    expected_answer = overrides.pop("expected_answer", "Beta")
    inference_metadata = overrides.pop(
        "inference_metadata", {"prompt_tokens": 10, "generated_tokens": 1}
    )
    attempts = overrides.pop("attempts", [])
    result: dict[str, Any] = {
        "run_id": "run_test0001",
        "challenge_index": index,
        "challenge_id": f"CH-{index + 1:03d}",
        "challenge_fingerprint": f"fp-{index}",
        "domain": "chart_reasoning",
        "difficulty": "easy",
        "question": "Which category has the highest sales?",
        "expected_answer": expected_answer,
        "expected_answer_json": json.dumps(expected_answer),
        "answer_type": "string",
        "image_data": TINY_PNG_BASE64,
        "image_format": "png",
        "image_width": 1,
        "image_height": 1,
        "image_color_mode": "RGB",
        "image_dpi": 96,
        "model_response": "Beta",
        "normalized_answer": "beta",
        "normalized_status": "ok",
        "correct": True,
        "score": 1,
        "latency_ms": 1000,
        "status": "evaluated",
        "failure_kind": None,
        "failure_reason": None,
        "inference_metadata": inference_metadata,
        "inference_metadata_json": json.dumps(inference_metadata),
        "attempts": attempts,
        "attempts_json": json.dumps(attempts),
        "created_at": BASE_TIME,
        "updated_at": BASE_TIME,
    }
    result.update(overrides)
    return result


def make_failure(index: int = 0, **overrides: Any) -> dict[str, Any]:
    """Infrastructure failure (for example a timeout) with no scored answer."""
    fields: dict[str, Any] = {
        "correct": None,
        "normalized_answer": None,
        "normalized_status": "unparseable",
        "model_response": "",
        "latency_ms": None,
        "status": "infrastructure_failure",
        "failure_kind": "inference",
        "failure_reason": "Ollama became unreachable during inference.",
    }
    fields.update(overrides)
    return make_result(index, **fields)


def make_model_answer_failure(index: int = 0, **overrides: Any) -> dict[str, Any]:
    """Model responded, but the response could not be scored; counts incorrect."""
    fields: dict[str, Any] = {
        "correct": False,
        "score": 0,
        "normalized_answer": None,
        "normalized_status": "unparseable",
        "model_response": "I cannot answer that.",
        "status": "model_answer_failure",
        "failure_kind": "model_answer",
        "failure_reason": "Model refused to answer the question.",
    }
    fields.update(overrides)
    return make_result(index, **fields)
