#!/usr/bin/env python3
"""Create a SQLite database seeded with the bundled demo challenges.

The default target is ``backend/data/demo_seeded.db``, a committed backup
database. Point the backend at it with::

    VISBENCH_DB_PATH=./data/demo_seeded.db .venv/bin/uvicorn app.main:app

Use ``--replace`` to discard any existing seeds in the target database before
writing the 10 bundled generator drafts.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[1]
DEFAULT_DB = BACKEND_DIR / "data" / "demo_seeded.db"


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--db",
        type=Path,
        default=DEFAULT_DB,
        help=f"SQLite database path (default: {DEFAULT_DB})",
    )
    parser.add_argument(
        "--replace",
        action="store_true",
        help="Delete existing challenge seeds before inserting the bundled drafts.",
    )
    parser.add_argument(
        "--no-verify",
        action="store_true",
        help="Skip rendering every seed once to confirm it produces a valid challenge.",
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    db_path = args.db.expanduser().resolve()
    db_path.parent.mkdir(parents=True, exist_ok=True)

    # config.py reads VISBENCH_DB_PATH at import time, so set it first.
    os.environ["VISBENCH_DB_PATH"] = str(db_path)
    sys.path.insert(0, str(BACKEND_DIR))

    from app import challenge_store  # noqa: E402
    from app.db import init_db  # noqa: E402

    init_db()
    drafts = challenge_store.load_default_drafts()
    if len(drafts) != 10:
        print(
            f"Expected 10 bundled drafts in {challenge_store.DEFAULT_SEED_PATH}, "
            f"found {len(drafts)}.",
            file=sys.stderr,
        )
        return 1

    stored = challenge_store.seed_challenges(
        drafts, origin="default", replace=args.replace
    )
    seeds = challenge_store.list_seeds()

    rendered = 0
    if not args.no_verify:
        rendered = len(challenge_store.render_all())

    print(f"Database: {db_path}")
    print(f"Seeded challenges: {len(seeds)}")
    if not args.no_verify:
        print(f"Rendered successfully: {rendered}")
    print(
        json.dumps(
            [
                {
                    "id": seed["id"],
                    "domain": seed["domain"],
                    "difficulty": seed["difficulty"],
                    "question": seed["question"],
                }
                for seed in seeds
            ],
            indent=2,
        )
    )
    verified = len(stored) == 10 and len(seeds) == 10
    if not args.no_verify:
        verified = verified and rendered == 10
    if not verified:
        print("Seed verification failed.", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
