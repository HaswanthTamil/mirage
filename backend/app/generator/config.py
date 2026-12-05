"""Runtime configuration for the visual challenge generator."""

from __future__ import annotations

import os
from dataclasses import dataclass, field


def _env_int(name: str, default: int) -> int:
    raw = os.getenv(name)
    if raw is None:
        return default
    try:
        return int(raw)
    except ValueError:
        return default


def _env_float(name: str, default: float) -> float:
    raw = os.getenv(name)
    if raw is None:
        return default
    try:
        return float(raw)
    except ValueError:
        return default


def _env_csv(name: str, default: tuple[str, ...]) -> tuple[str, ...]:
    raw = os.getenv(name)
    if raw is None:
        return default
    values = tuple(item.strip() for item in raw.split(",") if item.strip())
    return values or default


@dataclass(frozen=True)
class Settings:
    """Settings are read once at import time.

    Environment overrides:
      VISBENCH_MAX_CONCURRENT_RENDERS  (default 4)
      VISBENCH_RENDER_TIMEOUT_SECONDS   (default 20)
      VISBENCH_MAX_REQUEST_BYTES        (default 2 MiB)
      VISBENCH_CORS_ORIGINS             (comma separated)
    """

    max_concurrent_renders: int = field(
        default_factory=lambda: max(1, _env_int("VISBENCH_MAX_CONCURRENT_RENDERS", 4))
    )
    render_timeout_seconds: float = field(
        default_factory=lambda: max(
            1.0, _env_float("VISBENCH_RENDER_TIMEOUT_SECONDS", 20.0)
        )
    )
    max_request_bytes: int = field(
        default_factory=lambda: max(
            1024, _env_int("VISBENCH_MAX_REQUEST_BYTES", 2 * 1024 * 1024)
        )
    )
    cors_origins: tuple[str, ...] = field(
        default_factory=lambda: _env_csv(
            "VISBENCH_CORS_ORIGINS",
            ("http://localhost:3000", "http://127.0.0.1:3000"),
        )
    )


SETTINGS = Settings()
