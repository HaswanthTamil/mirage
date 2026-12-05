from app.normalization import (
    normalize_response,
    normalize_string,
    normalized_display,
)


def test_string_normalization_trims_collapses_and_lowercases():
    assert normalize_string("  The   Answer. ") == "the answer"


def test_string_response_keeps_sentence_for_comparator():
    result = normalize_response(
        "The Electronics category has the highest sales.", "string"
    )
    assert result.status == "ok"
    assert result.value == "the electronics category has the highest sales"


def test_integer_bare_and_embedded():
    assert normalize_response("42", "integer").value == 42
    assert normalize_response("The answer is 42.", "integer").value == 42
    assert normalize_response("There are 3 red circles.", "integer").value == 3


def test_integer_multiple_candidates_is_ambiguous():
    result = normalize_response("I can see either 2 or 3 circles.", "integer")
    assert result.status == "ambiguous"
    assert result.value is None


def test_integer_decimal_is_unparseable():
    assert normalize_response("The value is 3.5", "integer").status == "unparseable"


def test_integer_code_is_not_treated_as_a_number():
    assert normalize_response("M7Q-284", "integer").status == "unparseable"


def test_boolean_equivalents():
    assert normalize_response("true", "boolean").value is True
    assert normalize_response("yes", "boolean").value is True
    assert normalize_response("The answer is yes.", "boolean").value is True
    assert normalize_response("Yes, there are three.", "boolean").value is True
    assert normalize_response("false", "boolean").value is False
    assert normalize_response("no", "boolean").value is False


def test_boolean_conflict_is_ambiguous():
    result = normalize_response("It could be true or false.", "boolean")
    assert result.status == "ambiguous"


def test_boolean_vague_explanation_is_unparseable():
    assert normalize_response("The object is present.", "boolean").status == "unparseable"
    assert normalize_response("There is no red circle.", "boolean").status == "unparseable"


def test_empty_and_refusal_are_unparseable():
    assert normalize_response("", "string").status == "unparseable"
    assert normalize_response(None, "string").status == "unparseable"
    assert normalize_response("I cannot answer that.", "string").status == "unparseable"


def test_display_value():
    assert normalized_display(normalize_response("YES", "boolean")) == "true"
    assert normalized_display(normalize_response("42", "integer")) == "42"
    assert normalized_display(normalize_response("", "string")) is None
