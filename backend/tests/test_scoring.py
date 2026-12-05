from app.normalization import normalize_response
from app.scoring import score_answer


def score(expected, answer_type, response):
    return score_answer(
        expected, answer_type, normalize_response(response, answer_type)
    )


def test_exact_string_match():
    result = score("Electronics", "string", "Electronics")
    assert result.correct is True
    assert result.score == 1


def test_case_insensitive_string_match():
    assert score("Electronics", "string", "electronics").correct is True


def test_whitespace_differences_match():
    assert score("Electronics", "string", "  Electronics  ").correct is True


def test_different_string_is_incorrect():
    result = score("Circle", "string", "Square")
    assert result.correct is False
    assert result.score == 0


def test_string_embedded_in_sentence_matches_deterministically():
    result = score(
        "Electronics", "string", "The Electronics category has the highest sales."
    )
    assert result.correct is True
    assert result.normalized_answer == "electronics"


def test_exact_integer_match_and_mismatch():
    assert score(42, "integer", "42").correct is True
    assert score(42, "integer", "39").correct is False


def test_boolean_equivalents():
    assert score(True, "boolean", "yes").correct is True
    assert score(True, "boolean", "no").correct is False
    assert score(False, "boolean", "no").correct is True


def test_ambiguous_integer_scores_zero():
    result = score(2, "integer", "I can see either 2 or 3 circles.")
    assert result.correct is False
    assert result.score == 0
    assert result.normalized_answer is None


def test_empty_response_scores_zero():
    result = score("Electronics", "string", "")
    assert result.correct is False
    assert result.score == 0


def test_unsupported_answer_type_scores_zero():
    result = score("x", "float", "x")
    assert result.correct is False
    assert result.score == 0


def test_scoring_is_deterministic():
    first = score("Electronics", "string", "Electronics.")
    second = score("Electronics", "string", "Electronics.")
    assert first == second
