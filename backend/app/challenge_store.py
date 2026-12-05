"""SQLite-backed challenge seed store and on-demand renderer.

Users may seed challenges using the generator input contract (domain,
difficulty, question, answer, answer_type, visual_data). Only the draft is
stored; the image is rendered deterministically when an evaluation needs it.
"""

from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Any

from . import config, generator
from .db import db
from .utils import utc_now_iso

logger = logging.getLogger(__name__)

DEFAULT_SEED_PATH = config.BACKEND_DIR / "data" / "seed_challenges.json"

SEED_FIELDS = (
    "id",
    "domain",
    "difficulty",
    "question",
    "answer_json",
    "answer_type",
    "visual_data_json",
    "origin",
    "created_at",
)


def _seed_id(draft: dict[str, Any]) -> str:
    return f"seed_{generator.draft_fingerprint(draft)[:16]}"


def _row_to_seed(row) -> dict[str, Any]:
    seed = dict(row)
    try:
        seed["answer"] = json.loads(seed.get("answer_json") or "null")
    except ValueError:
        seed["answer"] = None
    try:
        seed["visual_data"] = json.loads(seed.get("visual_data_json") or "{}")
    except ValueError:
        seed["visual_data"] = {}
    return seed


def list_seeds(limit: int = 200) -> list[dict[str, Any]]:
    with db() as conn:
        rows = conn.execute(
            "SELECT * FROM challenge_seeds ORDER BY created_at, id LIMIT ?",
            (limit,),
        ).fetchall()
    return [_row_to_seed(row) for row in rows]


def count_seeds() -> int:
    with db() as conn:
        row = conn.execute("SELECT COUNT(*) AS count FROM challenge_seeds").fetchone()
    return int(row["count"] if row else 0)


def get_seed(seed_id: str) -> dict[str, Any] | None:
    with db() as conn:
        row = conn.execute(
            "SELECT * FROM challenge_seeds WHERE id = ?", (seed_id,)
        ).fetchone()
    return _row_to_seed(row) if row else None


def seed_challenges(
    drafts: list[Any], *, origin: str = "user", replace: bool = False
) -> list[dict[str, Any]]:
    """Validate and upsert generator drafts. Returns the stored records."""
    normalized: list[dict[str, Any]] = []
    for draft in drafts:
        canonical = generator.normalize_draft(draft)
        canonical["id"] = _seed_id(canonical)
        canonical["origin"] = origin
        canonical["created_at"] = utc_now_iso()
        normalized.append(canonical)

    with db() as conn:
        if replace:
            conn.execute("DELETE FROM challenge_seeds")
        for draft in normalized:
            values = {
                "id": draft["id"],
                "domain": draft["domain"],
                "difficulty": draft["difficulty"],
                "question": draft["question"],
                "answer_json": json.dumps(draft["answer"]),
                "answer_type": draft["answer_type"],
                "visual_data_json": json.dumps(
                    draft["visual_data"], sort_keys=True
                ),
                "origin": draft["origin"],
                "created_at": draft["created_at"],
            }
            columns = ", ".join(values)
            placeholders = ", ".join("?" for _ in values)
            conn.execute(
                f"INSERT INTO challenge_seeds ({columns}) VALUES ({placeholders}) "
                "ON CONFLICT(id) DO UPDATE SET "
                "domain=excluded.domain, difficulty=excluded.difficulty, "
                "question=excluded.question, answer_json=excluded.answer_json, "
                "answer_type=excluded.answer_type, "
                "visual_data_json=excluded.visual_data_json, "
                "origin=excluded.origin, created_at=excluded.created_at",
                tuple(values.values()),
            )
    return [get_seed(draft["id"]) or draft for draft in normalized]


def load_default_drafts() -> list[Any]:
    if not DEFAULT_SEED_PATH.is_file():
        return []
    try:
        payload = json.loads(DEFAULT_SEED_PATH.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        logger.exception("Could not read default challenge seeds at %s", DEFAULT_SEED_PATH)
        return []
    if isinstance(payload, dict):
        drafts = payload.get("challenges", [])
    else:
        drafts = payload
    return drafts if isinstance(drafts, list) else []


def ensure_seed_data() -> int:
    """Lazily populate the store with the bundled demo seeds when empty."""
    if count_seeds() > 0:
        return 0
    drafts = load_default_drafts()
    if not drafts:
        return 0
    seed_challenges(drafts, origin="default", replace=False)
    logger.info("Seeded %s default challenge drafts", len(drafts))
    return len(drafts)


def _seed_to_draft(seed: dict[str, Any]) -> dict[str, Any]:
    return {
        "domain": seed["domain"],
        "difficulty": seed["difficulty"],
        "question": seed["question"],
        "answer": seed["answer"],
        "answer_type": seed["answer_type"],
        "visual_data": seed["visual_data"],
    }


# Public alias used by the evaluation API when materializing stored seeds.
seed_to_draft = _seed_to_draft


def render_all() -> list[dict[str, Any]]:
    """Render every stored seed into a standardized challenge."""
    rendered: list[dict[str, Any]] = []
    for seed in list_seeds():
        try:
            rendered.append(generator.render_draft(_seed_to_draft(seed)))
        except generator.GeneratorError:
            logger.exception("Could not render stored challenge seed %s", seed["id"])
    return rendered


def public_seed(seed: dict[str, Any]) -> dict[str, Any]:
    return {
        "id": seed["id"],
        "domain": seed["domain"],
        "difficulty": seed["difficulty"],
        "question": seed["question"],
        "answer": seed["answer"],
        "answer_type": seed["answer_type"],
        "visual_data": seed["visual_data"],
        "origin": seed.get("origin", "user"),
        "created_at": seed["created_at"],
    }


def reset_to_defaults() -> int:
    with db() as conn:
        conn.execute("DELETE FROM challenge_seeds")
    return ensure_seed_data()


__all__ = [
    "DEFAULT_SEED_PATH",
    "count_seeds",
    "ensure_seed_data",
    "get_seed",
    "list_seeds",
    "public_seed",
    "render_all",
    "reset_to_defaults",
    "seed_challenges",
]
