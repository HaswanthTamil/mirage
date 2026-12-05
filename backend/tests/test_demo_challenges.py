from app import config
from app.constants import ANSWER_TYPES, DIFFICULTIES, DOMAINS
from app.schemas import validate_challenge

from make_demo_challenges import build_challenges


def test_demo_challenges_are_valid_and_cover_the_matrix():
    challenges = build_challenges()
    assert len(challenges) >= len(DOMAINS)

    seen_domains = set()
    seen_difficulties = set()
    seen_answer_types = set()
    fingerprints = set()

    for index, raw in enumerate(challenges):
        validation = validate_challenge(raw, index, config.settings.max_image_bytes)
        assert validation.challenge is not None, validation.error
        challenge = validation.challenge
        seen_domains.add(challenge.domain)
        seen_difficulties.add(challenge.difficulty)
        seen_answer_types.add(challenge.answer_type)
        fingerprints.add(challenge.fingerprint)

    assert seen_domains == set(DOMAINS)
    assert seen_difficulties == set(DIFFICULTIES)
    assert seen_answer_types == set(ANSWER_TYPES)
    assert len(fingerprints) == len(challenges)


def test_demo_challenges_are_deterministic():
    first = build_challenges()
    second = build_challenges()
    assert first == second
