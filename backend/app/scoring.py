"""Pure deterministic scoring. No network, no model, no randomness."""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any

from .normalization import NormalizedAnswer, normalize_string


@dataclass(frozen=True)
class ScoreResult:
    correct: bool
    score: int
    normalized_answer: str | None
    detail: str | None = None


def _contains_expected(model_text: str, expected_text: str) -> bool:
    if not expected_text:
        return False
    pattern = rf"(?<!\w){re.escape(expected_text)}(?!\w)"
    return re.search(pattern, model_text) is not None


def score_answer(
    expected: Any, answer_type: str, normalized: NormalizedAnswer
) -> ScoreResult:
    if normalized.status != "ok":
        return ScoreResult(
            correct=False,
            score=0,
            normalized_answer=None,
            detail=normalized.detail or "Response could not be scored.",
        )

    if answer_type == "string":
        expected_text = normalize_string(str(expected))
        model_text = str(normalized.value)
        if model_text == expected_text:
            return ScoreResult(True, 1, model_text)
        if _contains_expected(model_text, expected_text):
            return ScoreResult(
                True,
                1,
                expected_text,
                "Expected answer found inside the model response.",
            )
        return ScoreResult(False, 0, model_text)

    if answer_type == "integer":
        try:
            expected_value = int(expected)
        except (TypeError, ValueError):
            return ScoreResult(False, 0, None, "Expected answer is not an integer.")
        if isinstance(expected, bool):
            return ScoreResult(False, 0, None, "Expected answer is not an integer.")
        value = normalized.value
        if isinstance(value, bool) or not isinstance(value, int):
            return ScoreResult(False, 0, None, "Normalized answer is not an integer.")
        return ScoreResult(value == expected_value, 1 if value == expected_value else 0, str(value))

    if answer_type == "boolean":
        if not isinstance(expected, bool):
            return ScoreResult(False, 0, None, "Expected answer is not a boolean.")
        value = normalized.value
        if not isinstance(value, bool):
            return ScoreResult(False, 0, None, "Normalized answer is not a boolean.")
        return ScoreResult(
            value is expected,
            1 if value is expected else 0,
            "true" if value else "false",
        )

    return ScoreResult(False, 0, None, f"Unsupported answer type '{answer_type}'.")
