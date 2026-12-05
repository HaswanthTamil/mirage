"""Request schemas and per-challenge validation.

Challenges are validated one by one so a malformed item can be reported as an
input failure without silently disappearing from the run.
"""

from __future__ import annotations

import base64
import binascii
import hashlib
import io
import json
import re
from dataclasses import dataclass
from typing import Any

from PIL import Image
from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    ValidationError,
    field_validator,
    model_validator,
)

from .constants import (
    ANSWER_TYPE_ALIASES,
    ANSWER_TYPES,
    DIFFICULTIES,
    DOMAINS,
    PROMPT_VERSION,
)

PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"
MAX_DIMENSION = 4096
MODEL_NAME_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._:/@-]{0,199}$")
_WHITESPACE_RE = re.compile(r"\s+")


class EvaluationSettings(BaseModel):
    model_config = ConfigDict(extra="ignore")

    temperature: float = Field(default=0.0, ge=0.0, le=2.0)
    timeout_seconds: float = Field(default=120.0, gt=0.0, le=600.0)
    concurrency: int = Field(default=1, ge=1, le=4)

    @field_validator("concurrency")
    @classmethod
    def sequential_only(cls, value: int) -> int:
        if value != 1:
            raise ValueError(
                "Only sequential execution (concurrency=1) is supported in this MVP."
            )
        return value


class EvaluationRequest(BaseModel):
    model_config = ConfigDict(extra="ignore")

    # The demo accepts one or more catalog models. ``model`` stays supported so
    # older single-model clients keep working and is folded into ``models``.
    models: list[str] = Field(default_factory=list, max_length=10)
    model: str | None = Field(default=None, max_length=200)
    settings: EvaluationSettings = Field(default_factory=EvaluationSettings)
    # Raw challenge objects are validated individually below. This keeps one
    # malformed challenge from rejecting the whole benchmark. When omitted the
    # backend renders the stored SQLite challenge seeds on demand.
    challenges: list[Any] = Field(default_factory=list)
    challenge_count: int | None = Field(default=None, ge=1, le=500)

    @field_validator("models")
    @classmethod
    def model_identifiers(cls, values: list[str]) -> list[str]:
        cleaned: list[str] = []
        for raw in values:
            value = raw.strip()
            if not value:
                raise ValueError("Model identifiers must be non-empty.")
            if not MODEL_NAME_RE.fullmatch(value):
                raise ValueError("Model identifier contains unsupported characters.")
            if value not in cleaned:
                cleaned.append(value)
        return cleaned

    @field_validator("model")
    @classmethod
    def model_identifier(cls, value: str | None) -> str | None:
        if value is None:
            return None
        value = value.strip()
        if not MODEL_NAME_RE.fullmatch(value):
            raise ValueError("Model identifier contains unsupported characters.")
        return value

    @model_validator(mode="after")
    def require_models(self) -> "EvaluationRequest":
        if self.model and self.model not in self.models:
            self.models.insert(0, self.model)
        if not self.models:
            raise ValueError("Select at least one model.")
        return self


class SeedRequest(BaseModel):
    model_config = ConfigDict(extra="ignore")

    challenges: list[Any] = Field(min_length=1, max_length=500)
    replace: bool = False


class ImagePayload(BaseModel):
    model_config = ConfigDict(extra="allow")

    data: str
    format: str = "png"
    width: int
    height: int
    color_mode: str = "RGB"
    dpi: int = 96


class ChallengeShape(BaseModel):
    model_config = ConfigDict(extra="allow")

    image: ImagePayload
    question: str
    answer: Any = None
    answer_type: str
    difficulty: str
    domain: str


@dataclass(frozen=True)
class ValidatedChallenge:
    index: int
    challenge_id: str
    domain: str
    difficulty: str
    question: str
    answer: Any
    answer_type: str
    image_data: str
    image_format: str
    image_width: int
    image_height: int
    image_color_mode: str
    image_dpi: int
    image_sha256: str
    fingerprint: str


@dataclass(frozen=True)
class ChallengeValidation:
    challenge: ValidatedChallenge | None
    error: str | None
    fingerprint: str


def challenge_id_for(index: int) -> str:
    return f"CH-{index + 1:03d}"


def _pydantic_message(exc: ValidationError) -> str:
    """Format validation errors without echoing raw image/base64 input."""
    parts: list[str] = []
    for error in exc.errors(include_input=False, include_url=False):
        location = ".".join(str(part) for part in error.get("loc", ()))
        message = str(error.get("msg", "invalid value"))
        parts.append(f"{location}: {message}" if location else message)
    return "; ".join(parts) or "Challenge does not match the standardized schema."


def _clean_base64(data: str) -> str:
    value = data.strip()
    if value.startswith("data:"):
        _, _, value = value.partition(",")
    return _WHITESPACE_RE.sub("", value)


def _decode_image(
    data: str, max_bytes: int
) -> tuple[str, bytes, str, int, int, str]:
    encoded = _clean_base64(data)
    if not encoded:
        raise ValueError("image.data is empty.")
    max_encoded = ((max_bytes + 2) // 3) * 4 + 16
    if len(encoded) > max_encoded:
        raise ValueError("image.data exceeds the configured size limit.")
    try:
        binary = base64.b64decode(encoded, validate=True)
    except (binascii.Error, ValueError) as exc:
        raise ValueError("image.data is not valid Base64.") from exc
    if len(binary) > max_bytes:
        raise ValueError("Decoded image exceeds the configured size limit.")
    if not binary.startswith(PNG_SIGNATURE):
        raise ValueError("image.data is not a PNG image.")
    try:
        with Image.open(io.BytesIO(binary)) as image:
            image_format = image.format
            width, height = image.size
            mode = image.mode
            image.verify()
    except Exception as exc:  # Pillow raises several exception types
        raise ValueError("image.data could not be decoded as a PNG image.") from exc
    if image_format != "PNG":
        raise ValueError("image.format must be png.")
    if width <= 0 or height <= 0 or width > MAX_DIMENSION or height > MAX_DIMENSION:
        raise ValueError(
            f"Image dimensions must be between 1 and {MAX_DIMENSION} pixels."
        )
    if width * height > 16_000_000:
        raise ValueError("Image dimensions exceed the supported pixel count.")
    if mode != "RGB":
        raise ValueError("image.color_mode must be RGB.")
    return encoded, binary, "png", width, height, mode


def _validate_answer(answer: Any, answer_type: str) -> Any:
    if answer_type == "string":
        if not isinstance(answer, str) or not answer.strip():
            raise ValueError("answer must be a non-empty string.")
        return answer
    if answer_type == "integer":
        if isinstance(answer, bool) or not isinstance(answer, int):
            raise ValueError("answer must be an integer.")
        return answer
    if answer_type == "boolean":
        if not isinstance(answer, bool):
            raise ValueError("answer must be a boolean.")
        return answer
    raise ValueError("answer_type must be string, integer, or boolean.")


def validate_challenge(raw: Any, index: int, max_image_bytes: int) -> ChallengeValidation:
    challenge_id = challenge_id_for(index)

    def failed(message: str) -> ChallengeValidation:
        return ChallengeValidation(
            challenge=None,
            error=message,
            fingerprint=_raw_fingerprint(raw),
        )

    if not isinstance(raw, dict):
        return failed("Challenge must be a JSON object.")
    try:
        shape = ChallengeShape.model_validate(raw)
    except ValidationError as exc:
        return failed(_pydantic_message(exc))

    domain = shape.domain.strip()
    if domain not in DOMAINS:
        return failed(f"Unsupported domain '{domain}'.")
    difficulty = shape.difficulty.strip().lower()
    if difficulty not in DIFFICULTIES:
        return failed(
            f"Unsupported difficulty '{shape.difficulty}'. Use easy, medium, or hard."
        )

    question = _WHITESPACE_RE.sub(" ", shape.question).strip()
    if not question:
        return failed("question must be non-empty.")
    if len(question) > 4000:
        return failed("question exceeds the 4000 character limit.")

    answer_type = ANSWER_TYPE_ALIASES.get(shape.answer_type.strip().lower())
    if not answer_type or answer_type not in ANSWER_TYPES:
        return failed(
            "answer_type must be string, integer (or int), or boolean."
        )
    try:
        answer = _validate_answer(shape.answer, answer_type)
    except ValueError as exc:
        return failed(str(exc))

    declared_format = shape.image.format.strip().lower()
    if declared_format != "png":
        return failed("image.format must be png.")
    if not isinstance(shape.image.width, int) or not isinstance(
        shape.image.height, int
    ):
        return failed("image dimensions must be integers.")
    if shape.image.width <= 0 or shape.image.height <= 0:
        return failed("image dimensions must be positive.")
    if shape.image.dpi <= 0:
        return failed("image.dpi must be positive.")
    if shape.image.color_mode.upper() != "RGB":
        return failed("image.color_mode must be RGB.")

    try:
        encoded, binary, image_format, width, height, mode = _decode_image(
            shape.image.data, max_image_bytes
        )
    except ValueError as exc:
        return failed(str(exc))

    if (width, height) != (shape.image.width, shape.image.height):
        return failed(
            "Declared image dimensions do not match the decoded PNG "
            f"({width}x{height})."
        )
    if mode != shape.image.color_mode.upper():
        return failed("Declared image color_mode does not match the decoded PNG.")

    image_sha256 = hashlib.sha256(binary).hexdigest()
    fingerprint = _challenge_fingerprint(
        domain=domain,
        difficulty=difficulty,
        question=question,
        answer=answer,
        answer_type=answer_type,
        image_sha256=image_sha256,
        image_format=image_format,
        width=width,
        height=height,
        color_mode=mode,
        dpi=shape.image.dpi,
    )
    challenge = ValidatedChallenge(
        index=index,
        challenge_id=challenge_id,
        domain=domain,
        difficulty=difficulty,
        question=question,
        answer=answer,
        answer_type=answer_type,
        image_data=encoded,
        image_format=image_format,
        image_width=width,
        image_height=height,
        image_color_mode=mode,
        image_dpi=shape.image.dpi,
        image_sha256=image_sha256,
        fingerprint=fingerprint,
    )
    return ChallengeValidation(
        challenge=challenge, error=None, fingerprint=fingerprint
    )


def _challenge_fingerprint(**fields: Any) -> str:
    canonical = json.dumps(fields, sort_keys=True, separators=(",", ":"), default=str)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def _raw_fingerprint(raw: Any) -> str:
    try:
        canonical = json.dumps(
            raw, sort_keys=True, separators=(",", ":"), default=str
        )
    except Exception:
        canonical = repr(raw)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def compute_benchmark_fingerprint(fingerprints: list[str]) -> str:
    # Order-insensitive: the same challenge set shuffled is still the same
    # benchmark.
    payload = "\n".join(sorted(fingerprints))
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def compute_settings_fingerprint(settings: EvaluationSettings) -> str:
    payload = json.dumps(
        {
            "temperature": settings.temperature,
            "timeout_seconds": settings.timeout_seconds,
            "concurrency": settings.concurrency,
            "prompt_version": PROMPT_VERSION,
        },
        sort_keys=True,
        separators=(",", ":"),
    )
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()
