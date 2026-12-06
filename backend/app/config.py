"""Runtime configuration.

Everything is environment-driven so the service stays local and simple.
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent.parent

try:
    from dotenv import load_dotenv
except ImportError:  # Optional convenience; environment variables still work.
    load_dotenv = None

if load_dotenv is not None:
    # Values already present in the environment win over the .env file, which
    # keeps test and deployment overrides predictable.
    load_dotenv(BACKEND_DIR / ".env")

DEFAULT_VISION_PATTERNS = (
    r"(^|[/_-])llava",
    r"bakllava",
    r"moondream",
    r"vision",
    r"vl([:/_-]|$)",
    r"qwen2(\.5)?[-_]?vl",
    r"qwen2\.5vl",
    r"minicpm[-_]v",
    r"gemma3",
    r"mistral-small3\.[12]",
    r"granite3\.2-vision",
    r"phi4[-_]multimodal",
)


def _env_int(name: str, default: int) -> int:
    try:
        return int(os.getenv(name, str(default)))
    except ValueError:
        return default


def _env_float(name: str, default: float) -> float:
    try:
        return float(os.getenv(name, str(default)))
    except ValueError:
        return default


def _env_tuple(name: str) -> tuple[str, ...]:
    raw = os.getenv(name, "")
    return tuple(item.strip() for item in raw.split(",") if item.strip())


@dataclass(frozen=True)
class Settings:
    ollama_base_url: str
    db_path: Path
    cors_origins: tuple[str, ...]
    max_image_bytes: int
    max_output_tokens: int
    num_threads: int
    vision_patterns: tuple[str, ...]
    vision_allowlist: tuple[str, ...]

    @classmethod
    def from_env(cls) -> "Settings":
        db_path = os.getenv(
            "VISBENCH_DB_PATH", str(BACKEND_DIR / "data" / "evaluations.db")
        )
        origins = _env_tuple("VISBENCH_CORS_ORIGINS") or (
            "http://localhost:3000",
            "http://127.0.0.1:3000",
        )
        patterns = _env_tuple("VISBENCH_VISION_PATTERNS") or DEFAULT_VISION_PATTERNS
        return cls(
            ollama_base_url=os.getenv(
                "VISBENCH_OLLAMA_URL", "http://localhost:11434"
            ).rstrip("/"),
            db_path=Path(db_path).expanduser(),
            cors_origins=origins,
            max_image_bytes=_env_int("VISBENCH_MAX_IMAGE_MB", 12) * 1024 * 1024,
            # A single-answer prompt should never need a long generation. Capping
            # tokens keeps CPU-only vision models from rambling past the request
            # timeout (Qwen3-VL otherwise spends thousands of tokens "thinking").
            max_output_tokens=_env_int("VISBENCH_MAX_OUTPUT_TOKENS", 128),
            # Ollama sometimes picks a very small thread count on CPU. Set this
            # to pin inference to more cores; 0 keeps Ollama's auto-detection.
            num_threads=_env_int("VISBENCH_NUM_THREADS", 0),
            vision_patterns=patterns,
            vision_allowlist=_env_tuple("VISBENCH_VISION_MODELS"),
        )


settings = Settings.from_env()
