"""SQLite helpers. One short-lived connection per operation keeps things simple."""

from __future__ import annotations

import sqlite3
from contextlib import contextmanager
from typing import Iterator

from . import config

SCHEMA = """
CREATE TABLE IF NOT EXISTS runs (
    id TEXT PRIMARY KEY,
    batch_id TEXT,
    model TEXT NOT NULL,
    model_digest TEXT,
    ollama_version TEXT,
    status TEXT NOT NULL,
    settings_json TEXT NOT NULL,
    benchmark_fingerprint TEXT NOT NULL,
    settings_fingerprint TEXT NOT NULL,
    total_challenges INTEGER NOT NULL,
    completed INTEGER NOT NULL DEFAULT 0,
    evaluated INTEGER NOT NULL DEFAULT 0,
    correct INTEGER NOT NULL DEFAULT 0,
    incorrect INTEGER NOT NULL DEFAULT 0,
    infrastructure_failures INTEGER NOT NULL DEFAULT 0,
    domains_covered INTEGER NOT NULL DEFAULT 0,
    macro_accuracy REAL,
    micro_accuracy REAL,
    average_latency_ms REAL,
    error_message TEXT,
    created_at TEXT NOT NULL,
    started_at TEXT,
    finished_at TEXT,
    duration_ms INTEGER,
    execution_mode TEXT NOT NULL DEFAULT 'live'
);

CREATE TABLE IF NOT EXISTS batches (
    id TEXT PRIMARY KEY,
    challenge_count INTEGER NOT NULL,
    challenges_source TEXT NOT NULL,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS challenge_seeds (
    id TEXT PRIMARY KEY,
    domain TEXT NOT NULL,
    difficulty TEXT NOT NULL,
    question TEXT NOT NULL,
    answer_json TEXT NOT NULL,
    answer_type TEXT NOT NULL,
    visual_data_json TEXT NOT NULL,
    origin TEXT NOT NULL DEFAULT 'user',
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS results (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    run_id TEXT NOT NULL REFERENCES runs(id) ON DELETE CASCADE,
    challenge_index INTEGER NOT NULL,
    challenge_id TEXT NOT NULL,
    challenge_fingerprint TEXT,
    domain TEXT NOT NULL,
    difficulty TEXT NOT NULL,
    question TEXT NOT NULL,
    expected_answer_json TEXT NOT NULL,
    answer_type TEXT NOT NULL,
    image_data TEXT,
    image_format TEXT,
    image_width INTEGER,
    image_height INTEGER,
    image_color_mode TEXT,
    image_dpi INTEGER,
    model_response TEXT,
    normalized_answer TEXT,
    normalized_status TEXT,
    correct INTEGER,
    score REAL,
    latency_ms INTEGER,
    status TEXT NOT NULL,
    failure_kind TEXT,
    failure_reason TEXT,
    inference_metadata_json TEXT,
    attempts_json TEXT NOT NULL DEFAULT '[]',
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    UNIQUE (run_id, challenge_index)
);

CREATE INDEX IF NOT EXISTS idx_results_run ON results(run_id);
CREATE INDEX IF NOT EXISTS idx_results_fingerprint
    ON results(run_id, challenge_fingerprint);
CREATE INDEX IF NOT EXISTS idx_runs_created ON runs(created_at);
CREATE INDEX IF NOT EXISTS idx_runs_batch ON runs(batch_id);
CREATE INDEX IF NOT EXISTS idx_seeds_created ON challenge_seeds(created_at);
"""


def connect() -> sqlite3.Connection:
    config.settings.db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(
        str(config.settings.db_path),
        timeout=30,
        check_same_thread=False,
    )
    try:
        conn.row_factory = sqlite3.Row
        # Wait for concurrent writers instead of failing immediately. The
        # connect timeout only covers the initial lock, so keep the busy
        # handler set for every statement too.
        conn.execute("PRAGMA busy_timeout=5000")
        conn.execute("PRAGMA journal_mode=WAL")
        conn.execute("PRAGMA foreign_keys=ON")
    except Exception:
        # Never leak a half-configured connection when a PRAGMA fails (for
        # example on a filesystem that does not support WAL).
        conn.close()
        raise
    return conn


@contextmanager
def db() -> Iterator[sqlite3.Connection]:
    conn = connect()
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def init_db() -> None:
    with db() as conn:
        existing = conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name='runs'"
        ).fetchone()
        if existing:
            columns = {
                row["name"] for row in conn.execute("PRAGMA table_info(runs)")
            }
            if "batch_id" not in columns:
                conn.execute("ALTER TABLE runs ADD COLUMN batch_id TEXT")
        conn.executescript(SCHEMA)
