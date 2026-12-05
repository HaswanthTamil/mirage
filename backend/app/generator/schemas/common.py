"""Common request and response contracts for the generation engine."""

from __future__ import annotations

import re
from typing import Annotated, Any, Literal, Union

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

Difficulty = Literal["easy", "medium", "hard"]
AnswerType = Literal["string", "int", "integer", "boolean"]
Answer = Union[str, int, bool]

SUPPORTED_DIFFICULTIES: tuple[str, ...] = ("easy", "medium", "hard")
SUPPORTED_ANSWER_TYPES: tuple[str, ...] = ("string", "int", "integer", "boolean")

# Palette names accepted by renderers in addition to CSS-style hex colors.
PALETTE_NAMES: frozenset[str] = frozenset(
    {
        "oxide",
        "sage",
        "ochre",
        "blue",
        "ink",
        "paper",
        "white",
        "black",
        "gray",
        "grey",
        "red",
        "green",
        "yellow",
        "orange",
        "purple",
        "teal",
    }
)

_HEX_COLOR = re.compile(r"^#(?:[0-9a-fA-F]{3}|[0-9a-fA-F]{6})$")


def validate_color(value: str, *, field: str = "color") -> str:
    """Validate a named palette color or a hex color string."""

    candidate = value.strip()
    if not candidate:
        raise ValueError(f"{field} must not be empty")
    if candidate.lower() in PALETTE_NAMES or _HEX_COLOR.match(candidate):
        return candidate
    raise ValueError(
        f"{field} must be a hex color (for example #1f2933) or one of "
        f"{', '.join(sorted(PALETTE_NAMES))}"
    )


def answer_matches_type(answer: Any, answer_type: str) -> bool:
    """Return whether ``answer`` is exactly the declared JSON type.

    Python treats ``bool`` as a subclass of ``int``; a boolean must never be
    accepted as an integer answer.
    """

    if answer_type == "string":
        return isinstance(answer, str)
    if answer_type in {"int", "integer"}:
        return isinstance(answer, int) and not isinstance(answer, bool)
    if answer_type == "boolean":
        return isinstance(answer, bool)
    return False


class ChallengeRequest(BaseModel):
    """One user-authored challenge generation request."""

    model_config = ConfigDict(extra="forbid")

    domain: Annotated[str, Field(min_length=1)]
    difficulty: Difficulty
    visual_data: dict[str, Any]
    question: str
    answer: Answer
    answer_type: AnswerType

    @field_validator("question")
    @classmethod
    def _question_must_not_be_empty(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("question must not be empty")
        return value

    @model_validator(mode="before")
    @classmethod
    def _answer_must_match_declared_type(cls, data: Any) -> Any:
        if not isinstance(data, dict):
            return data
        answer_type = data.get("answer_type")
        if answer_type not in SUPPORTED_ANSWER_TYPES:
            return data
        if "answer" not in data or data.get("answer") is None:
            raise ValueError("answer must not be null")
        if not answer_matches_type(data["answer"], answer_type):
            if answer_type in {"int", "integer"}:
                expected = "an integer (booleans are not integers)"
            elif answer_type == "boolean":
                expected = "a boolean"
            else:
                expected = "a string"
            raise ValueError(
                f"answer must be {expected} when answer_type is {answer_type!r}"
            )
        return data


class ChallengeImage(BaseModel):
    """Canonical, normalized challenge image payload."""

    model_config = ConfigDict(extra="forbid")

    data: str
    format: Literal["png"] = "png"
    width: Literal[1024] = 1024
    height: Literal[1024] = 1024
    color_mode: Literal["RGB"] = "RGB"
    dpi: Literal[96] = 96


class ChallengeResponse(BaseModel):
    """The single canonical top-level response contract from the PRD."""

    model_config = ConfigDict(extra="forbid")

    image: ChallengeImage
    question: str
    answer: Answer
    answer_type: AnswerType
    difficulty: Difficulty
    domain: str


class CompatibleChallengeResponse(ChallengeResponse):
    """Frontend-compatible response that also carries validated visual data.

    The consumer contract in ``frontend/lib/api/types.ts`` extends the draft
    with the image, so it needs ``visual_data`` to evaluate the challenge. The
    canonical ``POST /api/v1/generate`` route stays PRD-exact; the compatibility
    route ``POST /api/v1/challenges/standardized`` adds this field.
    """

    visual_data: dict[str, Any]


class ErrorBody(BaseModel):
    code: str
    message: str
    details: list[dict[str, Any]] | None = None


class ErrorResponse(BaseModel):
    error: ErrorBody
