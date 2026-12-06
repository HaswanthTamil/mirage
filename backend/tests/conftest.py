"""Shared test fixtures. The database is redirected before app imports."""

from __future__ import annotations

import base64
import io
import os
import tempfile
from pathlib import Path

_TMP_DIR = tempfile.mkdtemp(prefix="visbench-tests-")
os.environ["VISBENCH_DB_PATH"] = str(Path(_TMP_DIR) / "test.db")
os.environ["VISBENCH_OLLAMA_URL"] = "http://ollama.test"
os.environ["VISBENCH_VISION_MODELS"] = ""
# Keep tests independent of a developer's backend/.env overrides.
os.environ["VISBENCH_NUM_THREADS"] = "0"

import pytest
from PIL import Image, ImageDraw

from app.db import db, init_db


@pytest.fixture(autouse=True)
def clean_database():
    init_db()
    with db() as conn:
        conn.execute("DELETE FROM results")
        conn.execute("DELETE FROM runs")
        conn.execute("DELETE FROM batches")
        conn.execute("DELETE FROM challenge_seeds")
    yield


@pytest.fixture
def png_base64():
    def make(seed: int = 0, size: int = 1024) -> str:
        image = Image.new(
            "RGB", (size, size), (240, 240 - (seed * 13) % 60, 230)
        )
        draw = ImageDraw.Draw(image)
        draw.rectangle([80, 80, size - 80, size - 80], outline=(20, 20, 20), width=6)
        draw.ellipse(
            [200 + seed * 10, 200, 500 + seed * 10, 500],
            fill=(200, 90, 70),
        )
        buffer = io.BytesIO()
        image.save(buffer, format="PNG", dpi=(96, 96))
        return base64.b64encode(buffer.getvalue()).decode("ascii")

    return make


@pytest.fixture
def challenge(png_base64):
    def make(
        *,
        question: str = "Which category has the highest sales?",
        answer="Electronics",
        answer_type: str = "string",
        domain: str = "chart_reasoning",
        difficulty: str = "medium",
        seed: int = 0,
    ) -> dict:
        return {
            "image": {
                "data": png_base64(seed),
                "format": "png",
                "width": 1024,
                "height": 1024,
                "color_mode": "RGB",
                "dpi": 96,
            },
            "question": question,
            "answer": answer,
            "answer_type": answer_type,
            "difficulty": difficulty,
            "domain": domain,
            "visual_data": {},
        }

    return make
