"""SQLite persistence for evaluation runs and individual results."""

from __future__ import annotations

import json
from typing import Any

from .db import db

RUN_FIELDS = {
    "id",
    "batch_id",
    "model",
    "model_digest",
    "ollama_version",
    "status",
    "settings_json",
    "benchmark_fingerprint",
    "settings_fingerprint",
    "total_challenges",
    "completed",
    "evaluated",
    "correct",
    "incorrect",
    "infrastructure_failures",
    "domains_covered",
    "macro_accuracy",
    "micro_accuracy",
    "average_latency_ms",
    "error_message",
    "created_at",
    "started_at",
    "finished_at",
    "duration_ms",
    "execution_mode",
}

RESULT_FIELDS = {
    "run_id",
    "challenge_index",
    "challenge_id",
    "challenge_fingerprint",
    "domain",
    "difficulty",
    "question",
    "expected_answer_json",
    "answer_type",
    "image_data",
    "image_format",
    "image_width",
    "image_height",
    "image_color_mode",
    "image_dpi",
    "model_response",
    "normalized_answer",
    "normalized_status",
    "correct",
    "score",
    "latency_ms",
    "status",
    "failure_kind",
    "failure_reason",
    "inference_metadata_json",
    "attempts_json",
    "created_at",
    "updated_at",
}


def _insert(conn, table: str, values: dict[str, Any]) -> None:
    columns = ", ".join(values)
    placeholders = ", ".join("?" for _ in values)
    conn.execute(
        f"INSERT INTO {table} ({columns}) VALUES ({placeholders})",
        tuple(values.values()),
    )


def create_run(run: dict[str, Any], results: list[dict[str, Any]]) -> None:
    with db() as conn:
        run_values = {key: value for key, value in run.items() if key in RUN_FIELDS}
        _insert(conn, "runs", run_values)
        for result in results:
            result_values = {
                key: value for key, value in result.items() if key in RESULT_FIELDS
            }
            # Results always belong to the run being created, regardless of any
            # stale run_id left on the caller's dictionaries.
            result_values["run_id"] = run["id"]
            _insert(conn, "results", result_values)


def update_run(run_id: str, **fields: Any) -> None:
    values = {key: value for key, value in fields.items() if key in RUN_FIELDS}
    if not values:
        return
    assignments = ", ".join(f"{key} = ?" for key in values)
    with db() as conn:
        conn.execute(
            f"UPDATE runs SET {assignments} WHERE id = ?",
            (*values.values(), run_id),
        )


def update_result(run_id: str, challenge_index: int, **fields: Any) -> None:
    values = {key: value for key, value in fields.items() if key in RESULT_FIELDS}
    if not values:
        return
    assignments = ", ".join(f"{key} = ?" for key in values)
    with db() as conn:
        conn.execute(
            f"UPDATE results SET {assignments} "
            "WHERE run_id = ? AND challenge_index = ?",
            (*values.values(), run_id, challenge_index),
        )


def get_run(run_id: str) -> dict[str, Any] | None:
    with db() as conn:
        row = conn.execute("SELECT * FROM runs WHERE id = ?", (run_id,)).fetchone()
    return _row_to_run(row) if row else None


def list_runs(limit: int = 200) -> list[dict[str, Any]]:
    with db() as conn:
        rows = conn.execute(
            "SELECT * FROM runs ORDER BY created_at DESC LIMIT ?", (limit,)
        ).fetchall()
    return [_row_to_run(row) for row in rows]


def list_unfinished_runs() -> list[dict[str, Any]]:
    with db() as conn:
        rows = conn.execute(
            "SELECT * FROM runs WHERE status IN ('queued', 'running') "
            "ORDER BY created_at"
        ).fetchall()
    return [_row_to_run(row) for row in rows]


def create_batch(batch: dict[str, Any]) -> None:
    with db() as conn:
        _insert(
            conn,
            "batches",
            {
                "id": batch["id"],
                "challenge_count": batch["challenge_count"],
                "challenges_source": batch["challenges_source"],
                "created_at": batch["created_at"],
            },
        )


def get_batch(batch_id: str) -> dict[str, Any] | None:
    with db() as conn:
        row = conn.execute(
            "SELECT * FROM batches WHERE id = ?", (batch_id,)
        ).fetchone()
    return dict(row) if row else None


def list_batch_runs(batch_id: str) -> list[dict[str, Any]]:
    with db() as conn:
        rows = conn.execute(
            "SELECT * FROM runs WHERE batch_id = ? ORDER BY created_at, id",
            (batch_id,),
        ).fetchall()
    return [_row_to_run(row) for row in rows]


def get_results(run_id: str) -> list[dict[str, Any]]:
    with db() as conn:
        rows = conn.execute(
            "SELECT * FROM results WHERE run_id = ? ORDER BY challenge_index",
            (run_id,),
        ).fetchall()
    return [_row_to_result(row) for row in rows]


def get_pending_results(run_id: str) -> list[dict[str, Any]]:
    with db() as conn:
        rows = conn.execute(
            "SELECT * FROM results WHERE run_id = ? AND status = 'pending' "
            "ORDER BY challenge_index",
            (run_id,),
        ).fetchall()
    return [_row_to_result(row) for row in rows]


def get_retryable_results(run_id: str) -> list[dict[str, Any]]:
    with db() as conn:
        rows = conn.execute(
            "SELECT * FROM results WHERE run_id = ? "
            "AND status = 'infrastructure_failure' "
            "AND failure_kind = 'inference' "
            "AND image_data IS NOT NULL "
            "ORDER BY challenge_index",
            (run_id,),
        ).fetchall()
    return [_row_to_result(row) for row in rows]


def _row_to_run(row) -> dict[str, Any]:
    run = dict(row)
    try:
        run["settings"] = json.loads(run.get("settings_json") or "{}")
    except ValueError:
        run["settings"] = {}
    return run


def _row_to_result(row) -> dict[str, Any]:
    result = dict(row)
    try:
        result["expected_answer"] = json.loads(
            result.get("expected_answer_json") or "null"
        )
    except ValueError:
        result["expected_answer"] = None
    try:
        result["inference_metadata"] = json.loads(
            result.get("inference_metadata_json") or "{}"
        )
    except ValueError:
        result["inference_metadata"] = {}
    try:
        result["attempts"] = json.loads(result.get("attempts_json") or "[]")
    except ValueError:
        result["attempts"] = []
    if result.get("correct") is not None:
        result["correct"] = bool(result["correct"])
    return result
