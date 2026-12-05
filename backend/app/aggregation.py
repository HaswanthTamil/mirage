"""Deterministic aggregation of scored results."""

from __future__ import annotations

import statistics
from typing import Any

from .constants import DIFFICULTIES, DOMAINS


def _accuracy(correct: int, total: int) -> float | None:
    if total == 0:
        return None
    return round((correct / total) * 100, 2)


def _is_completed(result: dict[str, Any]) -> bool:
    return result.get("status") in (
        "evaluated",
        "model_answer_failure",
        "infrastructure_failure",
    )


def aggregate_results(results: list[dict[str, Any]]) -> dict[str, Any]:
    evaluated_results = [
        result for result in results if result.get("correct") is not None
    ]
    infrastructure_failures = sum(
        1
        for result in results
        if result.get("status") == "infrastructure_failure"
    )

    domain_counts = {
        domain: {"correct": 0, "total": 0} for domain in DOMAINS
    }
    difficulty_counts = {
        difficulty: {"correct": 0, "total": 0}
        for difficulty in DIFFICULTIES
    }
    heatmap_counts = {
        (domain, difficulty): {"correct": 0, "total": 0}
        for domain in DOMAINS
        for difficulty in DIFFICULTIES
    }
    domain_latencies: dict[str, list[float]] = {domain: [] for domain in DOMAINS}

    for result in evaluated_results:
        domain = result.get("domain")
        difficulty = result.get("difficulty")
        correct = bool(result.get("correct"))
        if domain in domain_counts:
            domain_counts[domain]["total"] += 1
            domain_counts[domain]["correct"] += int(correct)
        if difficulty in difficulty_counts:
            difficulty_counts[difficulty]["total"] += 1
            difficulty_counts[difficulty]["correct"] += int(correct)
        cell = heatmap_counts.get((domain, difficulty))
        if cell is not None:
            cell["total"] += 1
            cell["correct"] += int(correct)
        latency = result.get("latency_ms")
        if domain in domain_latencies and isinstance(latency, (int, float)):
            domain_latencies[domain].append(float(latency))

    domain_scores = {
        domain: {
            "correct": counts["correct"],
            "total": counts["total"],
            "accuracy": _accuracy(counts["correct"], counts["total"]),
        }
        for domain, counts in domain_counts.items()
    }
    difficulty_scores = {
        difficulty: {
            "correct": counts["correct"],
            "total": counts["total"],
            "accuracy": _accuracy(counts["correct"], counts["total"]),
        }
        for difficulty, counts in difficulty_counts.items()
    }
    heatmap = [
        {
            "domain": domain,
            "difficulty": difficulty,
            "accuracy": _accuracy(
                heatmap_counts[(domain, difficulty)]["correct"],
                heatmap_counts[(domain, difficulty)]["total"],
            ),
        }
        for domain in DOMAINS
        for difficulty in DIFFICULTIES
    ]

    total = len(results)
    evaluated = len(evaluated_results)
    correct = sum(1 for result in evaluated_results if result.get("correct"))
    incorrect = evaluated - correct
    micro_accuracy = _accuracy(correct, evaluated)
    tested_domain_accuracies = [
        score["accuracy"]
        for score in domain_scores.values()
        if score["accuracy"] is not None
    ]
    macro_accuracy = (
        round(sum(tested_domain_accuracies) / len(tested_domain_accuracies), 2)
        if tested_domain_accuracies
        else None
    )

    latencies = sorted(
        float(result["latency_ms"])
        for result in evaluated_results
        if isinstance(result.get("latency_ms"), (int, float))
    )
    latency_stats = {
        "average_latency_ms": round(statistics.mean(latencies), 1)
        if latencies
        else None,
        "median_latency_ms": round(statistics.median(latencies), 1)
        if latencies
        else None,
        "min_latency_ms": round(min(latencies), 1) if latencies else None,
        "max_latency_ms": round(max(latencies), 1) if latencies else None,
    }
    per_domain_latency = {
        domain: round(statistics.mean(values), 1)
        for domain, values in domain_latencies.items()
        if values
    }

    return {
        "total_challenges": total,
        "completed": sum(1 for result in results if _is_completed(result)),
        "evaluated": evaluated,
        "correct": correct,
        "incorrect": incorrect,
        "infrastructure_failures": infrastructure_failures,
        "domains_covered": sum(
            1 for score in domain_scores.values() if score["total"] > 0
        ),
        "micro_accuracy": micro_accuracy,
        "macro_accuracy": macro_accuracy,
        "domain_scores": domain_scores,
        "difficulty_scores": difficulty_scores,
        "heatmap": heatmap,
        "latency_distribution": _latency_distribution(latencies),
        "latency_stats": latency_stats,
        "per_domain_latency": per_domain_latency,
    }


def _latency_distribution(latencies: list[float]) -> list[dict[str, Any]]:
    buckets = [
        ("< 1s", lambda value: value < 1000),
        ("1–2s", lambda value: 1000 <= value < 2000),
        ("2–3s", lambda value: 2000 <= value < 3000),
        ("3–4s", lambda value: 3000 <= value < 4000),
        ("4s+", lambda value: value >= 4000),
    ]
    return [
        {
            "range": label,
            "count": sum(1 for value in latencies if predicate(value)),
        }
        for label, predicate in buckets
    ]


def derive_status(total_challenges: int, results: list[dict[str, Any]]) -> str:
    if any(result.get("status") == "pending" for result in results):
        return "running"
    evaluated = sum(1 for result in results if result.get("correct") is not None)
    failures = sum(
        1
        for result in results
        if result.get("status") == "infrastructure_failure"
    )
    if evaluated == 0 and failures > 0:
        return "failed"
    if failures > 0 or evaluated < total_challenges:
        return "partial"
    return "completed"
