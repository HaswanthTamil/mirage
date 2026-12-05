import base64
import io

import pytest
from PIL import Image
from pydantic import ValidationError

from app import config
from app.schemas import (
    EvaluationRequest,
    EvaluationSettings,
    challenge_id_for,
    compute_benchmark_fingerprint,
    compute_settings_fingerprint,
    validate_challenge,
)

MAX_BYTES = config.settings.max_image_bytes


def test_challenge_id_is_one_based_and_padded():
    assert challenge_id_for(0) == "CH-001"
    assert challenge_id_for(9) == "CH-010"
    assert challenge_id_for(99) == "CH-100"


def test_valid_challenge_is_normalized_into_a_validated_record(challenge):
    validation = validate_challenge(challenge(), 0, MAX_BYTES)
    assert validation.error is None
    record = validation.challenge
    assert record is not None
    assert record.challenge_id == "CH-001"
    assert record.domain == "chart_reasoning"
    assert record.difficulty == "medium"
    assert record.answer_type == "string"
    assert record.image_format == "png"
    assert len(record.image_sha256) == 64
    assert record.fingerprint == validation.fingerprint


def test_data_uri_prefix_is_accepted_and_fingerprint_matches_plain(challenge):
    plain = challenge()
    prefixed = challenge()
    prefixed["image"]["data"] = "data:image/png;base64," + prefixed["image"]["data"]

    plain_record = validate_challenge(plain, 0, MAX_BYTES).challenge
    prefixed_record = validate_challenge(prefixed, 0, MAX_BYTES).challenge
    assert plain_record is not None and prefixed_record is not None
    assert plain_record.fingerprint == prefixed_record.fingerprint


def test_answer_type_alias_int_is_accepted(challenge):
    raw = challenge(answer=4, answer_type="int", domain="ocr")
    record = validate_challenge(raw, 0, MAX_BYTES).challenge
    assert record is not None
    assert record.answer_type == "integer"
    assert record.answer == 4


def test_question_whitespace_is_collapsed(challenge):
    raw = challenge(question="  How   many\n circles?  ")
    record = validate_challenge(raw, 0, MAX_BYTES).challenge
    assert record is not None
    assert record.question == "How many circles?"


@pytest.mark.parametrize(
    "mutate, expected_fragment",
    [
        (lambda raw: raw.pop("question"), "question"),
        (lambda raw: raw.__setitem__("question", "   "), "question must be non-empty"),
        (lambda raw: raw.__setitem__("domain", "astrology"), "Unsupported domain"),
        (lambda raw: raw.__setitem__("difficulty", "extreme"), "Unsupported difficulty"),
        (
            lambda raw: raw.update({"answer_type": "float", "answer": "x"}),
            "answer_type",
        ),
        (
            lambda raw: raw.update({"answer_type": "integer", "answer": "four"}),
            "answer must be an integer",
        ),
        (
            lambda raw: raw.update({"answer_type": "boolean", "answer": 1}),
            "answer must be a boolean",
        ),
        (
            lambda raw: raw.update({"answer_type": "string", "answer": ""}),
            "answer must be a non-empty string",
        ),
        (lambda raw: raw["image"].__setitem__("format", "gif"), "format must be png"),
        (lambda raw: raw["image"].__setitem__("dpi", 0), "dpi must be positive"),
        (
            lambda raw: raw["image"].__setitem__("color_mode", "RGBA"),
            "color_mode must be RGB",
        ),
        (
            lambda raw: raw["image"].__setitem__("width", 512),
            "dimensions do not match",
        ),
        (
            lambda raw: raw["image"].__setitem__("data", "@@@not-base64@@@"),
            "not valid Base64",
        ),
    ],
)
def test_invalid_challenge_fields_are_reported_without_crashing(
    challenge, mutate, expected_fragment
):
    raw = challenge()
    mutate(raw)
    validation = validate_challenge(raw, 3, MAX_BYTES)
    assert validation.challenge is None
    assert validation.error is not None
    assert expected_fragment.lower() in validation.error.lower()
    # The failed validation still carries a fingerprint so the benchmark
    # composition is stable.
    assert len(validation.fingerprint) == 64


def test_non_object_challenge_is_rejected():
    validation = validate_challenge(["not", "an", "object"], 0, MAX_BYTES)
    assert validation.challenge is None
    assert "JSON object" in (validation.error or "")


def test_non_png_bytes_are_rejected(challenge):
    raw = challenge()
    raw["image"]["data"] = base64.b64encode(b"definitely not a png").decode()
    validation = validate_challenge(raw, 0, MAX_BYTES)
    assert validation.challenge is None
    assert "PNG" in (validation.error or "")


def test_grayscale_png_is_rejected(challenge):
    buffer = io.BytesIO()
    Image.new("L", (64, 64), 128).save(buffer, format="PNG", dpi=(96, 96))
    raw = challenge()
    raw["image"].update(
        {
            "data": base64.b64encode(buffer.getvalue()).decode(),
            "width": 64,
            "height": 64,
        }
    )
    validation = validate_challenge(raw, 0, MAX_BYTES)
    assert validation.challenge is None
    assert "color_mode" in (validation.error or "").lower()


def test_oversized_image_is_rejected(challenge):
    validation = validate_challenge(challenge(), 0, max_image_bytes=16)
    assert validation.challenge is None
    assert "size limit" in (validation.error or "").lower()


def test_fingerprint_changes_when_question_changes(challenge):
    first = validate_challenge(challenge(question="Question A"), 0, MAX_BYTES)
    second = validate_challenge(challenge(question="Question B"), 0, MAX_BYTES)
    assert first.fingerprint != second.fingerprint


def test_fingerprint_is_stable_for_identical_challenges(challenge):
    first = validate_challenge(challenge(), 0, MAX_BYTES)
    second = validate_challenge(challenge(), 1, MAX_BYTES)
    assert first.fingerprint == second.fingerprint
    assert first.challenge is not None and second.challenge is not None
    # Challenge IDs differ but the content fingerprint is identical.
    assert first.challenge.challenge_id != second.challenge.challenge_id


def test_benchmark_fingerprint_is_order_insensitive():
    assert compute_benchmark_fingerprint(["a", "b", "c"]) == (
        compute_benchmark_fingerprint(["c", "a", "b"])
    )
    assert compute_benchmark_fingerprint(["a", "b"]) != (
        compute_benchmark_fingerprint(["a", "c"])
    )


def test_settings_fingerprint_tracks_inference_settings():
    base = compute_settings_fingerprint(EvaluationSettings())
    warmer = compute_settings_fingerprint(
        EvaluationSettings(temperature=0.7, timeout_seconds=120, concurrency=1)
    )
    longer = compute_settings_fingerprint(
        EvaluationSettings(temperature=0, timeout_seconds=240, concurrency=1)
    )
    assert base != warmer
    assert base != longer
    assert warmer != longer


def test_settings_defaults():
    settings = EvaluationSettings()
    assert settings.temperature == 0
    assert settings.timeout_seconds == 120
    assert settings.concurrency == 1


@pytest.mark.parametrize(
    "payload",
    [
        {"concurrency": 2},
        {"temperature": -0.5},
        {"temperature": 2.5},
        {"timeout_seconds": 0},
        {"timeout_seconds": 601},
    ],
)
def test_invalid_settings_are_rejected(payload):
    with pytest.raises(ValidationError):
        EvaluationSettings(**payload)


def test_evaluation_request_trims_model_and_ignores_extra_fields(challenge):
    request = EvaluationRequest(
        model="  llava:latest  ",
        settings={"temperature": 0, "timeout_seconds": 120, "concurrency": 1},
        challenges=[challenge()],
        unexpected="ignored",
    )
    assert request.model == "llava:latest"
    assert len(request.challenges) == 1


def test_evaluation_request_rejects_bad_model_name(challenge):
    with pytest.raises(ValidationError):
        EvaluationRequest(model="bad model!", challenges=[challenge()])


def test_evaluation_request_allows_an_empty_challenge_list():
    request = EvaluationRequest(
        model="llava:latest",
        settings={"temperature": 0, "timeout_seconds": 120, "concurrency": 1},
        challenges=[],
    )
    assert request.challenges == []
    assert request.models == ["llava:latest"]


def test_evaluation_request_requires_at_least_one_model():
    with pytest.raises(ValidationError):
        EvaluationRequest(challenges=[])


def test_evaluation_request_accepts_multiple_models_and_dedupes():
    request = EvaluationRequest(
        models=["qwen3-vl:2b", "moondream:1.8b", "qwen3-vl:2b"],
        challenge_count=5,
    )
    assert request.models == ["qwen3-vl:2b", "moondream:1.8b"]
    assert request.challenge_count == 5
