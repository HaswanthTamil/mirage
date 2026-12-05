"""Deterministic response normalization.

The normalizer never calls a model and never uses the expected answer. It only
applies type-specific text rules so the comparator in ``scoring.py`` receives a
stable representation.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Literal

NormalizationStatus = Literal["ok", "unparseable", "ambiguous"]

_WHITESPACE_RE = re.compile(r"\s+")
_ANSWER_PREFIX_RE = re.compile(
    r"^(?:the\s+)?(?:final\s+)?answer\s*(?:is|:)\s*", re.IGNORECASE
)
_TRAILING_PUNCT_RE = re.compile(r"[.!?]+$")
_INTEGER_RE = re.compile(r"(?<![\w.-])-?\d+(?!\w)")
_DECIMAL_RE = re.compile(r"(?<![\w.])\d+\.\d+(?![\w.])")
_BOOLEAN_TERM_RE = re.compile(r"\b(true|false|yes|no)\b", re.IGNORECASE)
_BOOLEAN_ANSWER_RE = re.compile(
    r"\b(?:the\s+)?(?:final\s+)?answer\s*(?:is|:)\s*(true|false|yes|no)\b",
    re.IGNORECASE,
)
_BOOLEAN_START_RE = re.compile(r"^(true|false|yes|no)\b", re.IGNORECASE)
_BOOLEAN_END_RE = re.compile(r"\b(true|false|yes|no)\s*[.!]?\s*$", re.IGNORECASE)
_QUOTES = " \t\r\n\"'`\u201c\u201d\u2018\u2019"
_REFUSAL_RE = re.compile(
    r"^(?:"
    r"i\s*(?:cannot|can't|can not|am unable|'m unable)"
    r"|i\s+(?:do not|don't)\s+know"
    r"|i(?:'m| am)\s+not\s+able"
    r"|unable\s+to\s+(?:answer|determine|tell)"
    r"|sorry\b"
    r"|as\s+an\s+ai\b"
    r")",
    re.IGNORECASE,
)

_TRUE_TERMS = {"true", "yes"}
_FALSE_TERMS = {"false", "no"}


@dataclass(frozen=True)
class NormalizedAnswer:
    value: str | int | bool | None
    status: NormalizationStatus
    detail: str | None = None


def _collapse(value: str) -> str:
    return _WHITESPACE_RE.sub(" ", value).strip()


def _strip_wrapping(text: str) -> str:
    return text.strip(_QUOTES)


def normalize_string(value: str) -> str:
    """Trim, collapse whitespace, strip answer framing, and lowercase."""
    text = _collapse(str(value))
    text = _strip_wrapping(text)
    text = _ANSWER_PREFIX_RE.sub("", text)
    text = _TRAILING_PUNCT_RE.sub("", text)
    return text.strip().lower()


def _normalize_integer(response: str) -> NormalizedAnswer:
    text = _collapse(response)
    if not text:
        return NormalizedAnswer(None, "unparseable", "Response is empty.")
    if _DECIMAL_RE.search(text):
        return NormalizedAnswer(
            None,
            "unparseable",
            "Response contains a decimal number; integer answers must be exact.",
        )
    matches = _INTEGER_RE.findall(text)
    if not matches:
        return NormalizedAnswer(
            None, "unparseable", "No integer answer could be identified."
        )
    values = {int(match) for match in matches}
    if len(values) > 1:
        return NormalizedAnswer(
            None,
            "ambiguous",
            "Response contains multiple candidate integers.",
        )
    return NormalizedAnswer(next(iter(values)), "ok")


def _normalize_boolean(response: str) -> NormalizedAnswer:
    text = _collapse(response)
    text = _strip_wrapping(text)
    text = _TRAILING_PUNCT_RE.sub("", text).strip()
    if not text:
        return NormalizedAnswer(None, "unparseable", "Response is empty.")

    lowered = text.lower()
    if lowered in _TRUE_TERMS:
        return NormalizedAnswer(True, "ok")
    if lowered in _FALSE_TERMS:
        return NormalizedAnswer(False, "ok")

    terms = [term.lower() for term in _BOOLEAN_TERM_RE.findall(lowered)]
    true_hits = [term for term in terms if term in _TRUE_TERMS]
    false_hits = [term for term in terms if term in _FALSE_TERMS]
    if true_hits and false_hits:
        return NormalizedAnswer(
            None,
            "ambiguous",
            "Response contains conflicting true/false statements.",
        )
    if not terms:
        return NormalizedAnswer(
            None, "unparseable", "No explicit true/false or yes/no answer found."
        )

    explicit = (
        _BOOLEAN_ANSWER_RE.search(lowered)
        or _BOOLEAN_START_RE.match(lowered)
        or _BOOLEAN_END_RE.search(lowered)
    )
    if not explicit:
        return NormalizedAnswer(
            None,
            "unparseable",
            "Boolean answer is not explicit enough to score.",
        )
    term = explicit.group(1).lower()
    return NormalizedAnswer(term in _TRUE_TERMS, "ok")


def normalize_response(response: str | None, answer_type: str) -> NormalizedAnswer:
    if response is None:
        return NormalizedAnswer(None, "unparseable", "No response was received.")
    text = _collapse(str(response))
    if not text:
        return NormalizedAnswer(None, "unparseable", "Response is empty.")
    if _REFUSAL_RE.match(text):
        return NormalizedAnswer(
            None, "unparseable", "Model refused to answer the question."
        )
    if answer_type == "string":
        value = normalize_string(text)
        if not value:
            return NormalizedAnswer(None, "unparseable", "Response is empty.")
        return NormalizedAnswer(value, "ok")
    if answer_type == "integer":
        return _normalize_integer(text)
    if answer_type == "boolean":
        return _normalize_boolean(text)
    return NormalizedAnswer(
        None, "unparseable", f"Unsupported answer type '{answer_type}'."
    )


def normalized_display(normalized: NormalizedAnswer) -> str | None:
    if normalized.status != "ok":
        return None
    if isinstance(normalized.value, bool):
        return "true" if normalized.value else "false"
    return str(normalized.value)
