"""Structured API projections for runs, reports, overview, and comparison."""

from __future__ import annotations

import statistics
from typing import Any

from .aggregation import aggregate_results
from .constants import DIFFICULTIES, DIFFICULTY_LABELS, DOMAIN_LABELS, DOMAINS

PLACEHOLDER_IMAGE = (
    "data:image/png;base64,"
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk"
    "+A8AAQUBAScY42YAAAAASUVORK5CYII="
)


def _run_accuracy(run: dict[str, Any]) -> float | None:
    if run.get("macro_accuracy") is not None:
        return run["macro_accuracy"]
    return run.get("micro_accuracy")


def run_to_api(run: dict[str, Any]) -> dict[str, Any]:
    completed = int(run.get("completed") or 0)
    total = int(run.get("total_challenges") or 0)
    return {
        "id": run["id"],
        "batch_id": run.get("batch_id"),
        "model": run["model"],
        "model_digest": run.get("model_digest"),
        "challenge_count": total,
        "accuracy": _run_accuracy(run),
        "status": run["status"],
        "started_at": run.get("started_at") or run.get("created_at"),
        "duration_ms": run.get("duration_ms"),
        "execution_mode": run.get("execution_mode") or "live",
        "benchmark_fingerprint": run.get("benchmark_fingerprint"),
        "completed_challenges": completed,
        "remaining_challenges": max(0, total - completed),
        "correct": int(run.get("correct") or 0),
        "incorrect": int(run.get("incorrect") or 0),
        "execution_failures": int(run.get("infrastructure_failures") or 0),
        # Extra context (ignored by the current frontend types).
        "macro_accuracy": run.get("macro_accuracy"),
        "micro_accuracy": run.get("micro_accuracy"),
        "average_latency_ms": run.get("average_latency_ms"),
        "ollama_version": run.get("ollama_version"),
        "finished_at": run.get("finished_at"),
        "error_message": run.get("error_message"),
        "settings": run.get("settings") or {},
    }


def _safe_metadata(result: dict[str, Any]) -> dict[str, str | int | float | bool]:
    metadata = result.get("inference_metadata") or {}
    safe: dict[str, str | int | float | bool] = {
        key: value
        for key, value in metadata.items()
        if isinstance(value, (str, int, float, bool))
    }
    attempts = result.get("attempts") or []
    if attempts:
        safe.setdefault("attempts", len(attempts))
    return safe


def result_to_api(result: dict[str, Any]) -> dict[str, Any]:
    image_data = result.get("image_data")
    image_preview = (
        f"data:image/{result.get('image_format') or 'png'};base64,{image_data}"
        if image_data
        else PLACEHOLDER_IMAGE
    )
    return {
        "challenge_id": result["challenge_id"],
        "domain": result["domain"],
        "difficulty": result["difficulty"],
        "question": result["question"],
        "expected_answer": result.get("expected_answer"),
        "model_response": result.get("model_response") or "",
        "normalized_answer": result.get("normalized_answer"),
        "correct": result.get("correct"),
        "latency_ms": result.get("latency_ms"),
        "status": result["status"],
        "failure_reason": result.get("failure_reason"),
        "image_preview": image_preview,
        "inference_metadata": _safe_metadata(result),
        # Extra context for inspection.
        "challenge_index": result.get("challenge_index"),
        "answer_type": result.get("answer_type"),
        "failure_kind": result.get("failure_kind"),
        "score": result.get("score"),
        "attempts": len(result.get("attempts") or []),
    }


def build_report(run: dict[str, Any], results: list[dict[str, Any]]) -> dict[str, Any]:
    aggregation = aggregate_results(results)
    visible_results = [
        result for result in results if result.get("status") != "pending"
    ]
    latency_stats = aggregation["latency_stats"]
    return {
        "run_id": run["id"],
        "model": run["model"],
        "model_digest": run.get("model_digest") or "unavailable",
        "status": run["status"],
        "is_demo": False,
        "summary": {
            "macro_accuracy": aggregation["macro_accuracy"],
            "micro_accuracy": aggregation["micro_accuracy"],
            "evaluated": aggregation["evaluated"],
            "correct": aggregation["correct"],
            "incorrect": aggregation["incorrect"],
            "infrastructure_failures": aggregation["infrastructure_failures"],
            "average_latency_ms": latency_stats["average_latency_ms"],
            "challenge_count": run["total_challenges"],
            "domains_covered": aggregation["domains_covered"],
        },
        "domain_scores": [
            {
                "label": domain,
                "value": aggregation["domain_scores"][domain]["accuracy"],
                "correct": aggregation["domain_scores"][domain]["correct"],
                "total": aggregation["domain_scores"][domain]["total"],
            }
            for domain in DOMAINS
        ],
        "difficulty_scores": [
            {
                "label": difficulty,
                "value": aggregation["difficulty_scores"][difficulty]["accuracy"],
                "correct": aggregation["difficulty_scores"][difficulty]["correct"],
                "total": aggregation["difficulty_scores"][difficulty]["total"],
            }
            for difficulty in DIFFICULTIES
        ],
        "heatmap": aggregation["heatmap"],
        "latency_distribution": aggregation["latency_distribution"],
        "performance": {
            "average_latency_ms": latency_stats["average_latency_ms"],
            "median_latency_ms": latency_stats["median_latency_ms"],
            "min_latency_ms": latency_stats["min_latency_ms"],
            "max_latency_ms": latency_stats["max_latency_ms"],
            "total_execution_time_ms": run.get("duration_ms"),
            "per_domain_latency_ms": aggregation["per_domain_latency"],
        },
        "results": [result_to_api(result) for result in visible_results],
        # Extra run context.
        "ollama_version": run.get("ollama_version"),
        "benchmark_fingerprint": run.get("benchmark_fingerprint"),
        "settings_fingerprint": run.get("settings_fingerprint"),
        "settings": run.get("settings") or {},
        "started_at": run.get("started_at") or run.get("created_at"),
        "finished_at": run.get("finished_at"),
        "error_message": run.get("error_message"),
    }


def _batch_status(runs: list[dict[str, Any]]) -> str:
    statuses = [run.get("status") for run in runs]
    if not statuses:
        return "failed"
    if any(status == "running" for status in statuses):
        return "running"
    if any(status == "queued" for status in statuses):
        return "queued"
    if all(status == "completed" for status in statuses):
        return "completed"
    if any(status in ("completed", "partial") for status in statuses):
        return "partial"
    return "failed"


def batch_to_api(
    batch: dict[str, Any], runs: list[dict[str, Any]]
) -> dict[str, Any]:
    return {
        "id": batch["id"],
        "batch_id": batch["id"],
        "status": _batch_status(runs),
        "challenge_count": int(batch.get("challenge_count") or 0),
        "challenges_source": batch.get("challenges_source") or "user",
        "created_at": batch.get("created_at"),
        "runs": [run_to_api(run) for run in runs],
    }


def build_batch_report(
    batch: dict[str, Any],
    runs: list[dict[str, Any]],
    results_by_run: dict[str, list[dict[str, Any]]],
) -> dict[str, Any]:
    return {
        "batch": batch_to_api(batch, runs),
        "reports": [
            build_report(run, results_by_run.get(run["id"], [])) for run in runs
        ],
    }


def build_overview(
    runs: list[dict[str, Any]],
    results_by_run: dict[str, list[dict[str, Any]]],
) -> dict[str, Any]:
    completedish = [
        run for run in runs if run.get("status") in ("completed", "partial")
    ]
    scores = [
        float(run["macro_accuracy"])
        for run in completedish
        if run.get("macro_accuracy") is not None
    ]
    all_results = [
        result
        for run in completedish
        for result in results_by_run.get(run["id"], [])
    ]
    aggregation = aggregate_results(all_results)
    recent_runs = runs[:5]
    recent_activity = [
        {
            "id": run["id"],
            "label": _activity_label(run.get("status")),
            "detail": _activity_detail(run),
            "occurred_at": run.get("finished_at") or run.get("created_at"),
        }
        for run in recent_runs
    ]
    unique_models = {
        run.get("model_digest") or run["model"]
        for run in runs
        if int(run.get("evaluated") or 0) > 0
    }
    return {
        "total_challenges": sum(int(run.get("total_challenges") or 0) for run in runs),
        "total_runs": len(runs),
        "models_evaluated": len(unique_models),
        "average_score": round(statistics.mean(scores), 2) if scores else None,
        "recent_runs": [run_to_api(run) for run in recent_runs],
        "domain_scores": [
            {
                "label": DOMAIN_LABELS[domain],
                "value": aggregation["domain_scores"][domain]["accuracy"],
            }
            for domain in DOMAINS
        ],
        "difficulty_scores": [
            {
                "label": DIFFICULTY_LABELS[difficulty],
                "value": aggregation["difficulty_scores"][difficulty]["accuracy"],
            }
            for difficulty in DIFFICULTIES
        ],
        "recent_activity": recent_activity,
    }


def _activity_label(status: str | None) -> str:
    return {
        "completed": "Evaluation completed",
        "partial": "Evaluation partial",
        "failed": "Evaluation failed",
        "running": "Evaluation running",
        "queued": "Evaluation queued",
    }.get(status or "", "Evaluation updated")


def _activity_detail(run: dict[str, Any]) -> str:
    accuracy = _run_accuracy(run)
    if accuracy is None:
        return f"{run['model']} · no scored challenges"
    return f"{run['model']} · {accuracy:.1f}% domain-balanced accuracy"


def build_comparison(
    runs: list[dict[str, Any]],
    results_by_run: dict[str, list[dict[str, Any]]],
    run_a: str | None = None,
    run_b: str | None = None,
) -> dict[str, Any]:
    completed = [run for run in runs if run.get("status") == "completed"]
    by_id = {run["id"]: run for run in completed}

    pair: tuple[dict[str, Any], dict[str, Any]] | None = None
    if run_a and run_b and run_a in by_id and run_b in by_id and run_a != run_b:
        pair = (by_id[run_a], by_id[run_b])
    else:
        for index, first in enumerate(completed):
            for second in completed[index + 1 :]:
                if (
                    first.get("benchmark_fingerprint")
                    == second.get("benchmark_fingerprint")
                    and first.get("settings_fingerprint")
                    == second.get("settings_fingerprint")
                ):
                    pair = (first, second)
                    break
            if pair:
                break

    ordered = completed
    if pair:
        # Put the comparable pair first so the frontend's default two
        # selections are the fair pair.
        ordered = [pair[0], pair[1]] + [
            run for run in completed if run["id"] not in {pair[0]["id"], pair[1]["id"]}
        ]

    disagreements = (
        _find_disagreements(pair[0], pair[1], results_by_run) if pair else []
    )
    return {
        "runs": [_comparison_run(run, results_by_run) for run in ordered],
        "disagreements": disagreements,
        "is_demo": False,
    }


def _comparison_run(
    run: dict[str, Any], results_by_run: dict[str, list[dict[str, Any]]]
) -> dict[str, Any]:
    aggregation = aggregate_results(results_by_run.get(run["id"], []))
    return {
        "id": run["id"],
        "model": run["model"],
        "digest": run.get("model_digest") or "unavailable",
        "macro_accuracy": float(run.get("macro_accuracy") or 0.0),
        "micro_accuracy": float(run.get("micro_accuracy") or 0.0),
        "average_latency_ms": float(run.get("average_latency_ms") or 0.0),
        "benchmark_fingerprint": run.get("benchmark_fingerprint") or "",
        "settings_fingerprint": run.get("settings_fingerprint") or "",
        "domain_scores": {
            domain: aggregation["domain_scores"][domain]["accuracy"]
            for domain in DOMAINS
        },
        "difficulty_scores": {
            difficulty: aggregation["difficulty_scores"][difficulty]["accuracy"]
            for difficulty in DIFFICULTIES
        },
    }


def _answer_display(result: dict[str, Any]) -> str:
    if result.get("normalized_answer") is not None:
        return str(result["normalized_answer"])
    response = (result.get("model_response") or "").strip()
    if not response:
        return "(no answer)"
    return response[:160]


def _find_disagreements(
    first: dict[str, Any],
    second: dict[str, Any],
    results_by_run: dict[str, list[dict[str, Any]]],
) -> list[dict[str, Any]]:
    first_results = {
        result.get("challenge_fingerprint"): result
        for result in results_by_run.get(first["id"], [])
        if result.get("challenge_fingerprint")
        and result.get("correct") is not None
    }
    second_results = {
        result.get("challenge_fingerprint"): result
        for result in results_by_run.get(second["id"], [])
        if result.get("challenge_fingerprint")
        and result.get("correct") is not None
    }
    disagreements: list[dict[str, Any]] = []
    for fingerprint, result in sorted(
        first_results.items(), key=lambda item: item[1]["challenge_index"]
    ):
        other = second_results.get(fingerprint)
        if other is None:
            continue
        first_answer = _answer_display(result)
        second_answer = _answer_display(other)
        if result["correct"] == other["correct"] and first_answer == second_answer:
            continue
        disagreements.append(
            {
                "challenge_id": result["challenge_id"],
                "domain": result["domain"],
                "model_a_answer": first_answer,
                "model_b_answer": second_answer,
                "expected_answer": result.get("expected_answer"),
                "model_a_correct": bool(result["correct"]),
                "model_b_correct": bool(other["correct"]),
            }
        )
    return disagreements
