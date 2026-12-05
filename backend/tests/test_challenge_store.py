from app import challenge_store, config, generator
from app.schemas import validate_challenge

OCR_DRAFT = {
    "domain": "ocr",
    "difficulty": "easy",
    "question": "What is the reference code?",
    "answer": "INV-2841",
    "answer_type": "string",
    "visual_data": {"text": "INV-2841", "font_size": 64},
}


def test_bundled_seed_file_is_valid_and_complete():
    drafts = challenge_store.load_default_drafts()
    assert len(drafts) == 10
    assert {draft["domain"] for draft in drafts} == {
        "chart_reasoning",
        "ocr",
        "object_recognition",
        "spatial_reasoning",
        "pattern_recognition",
    }

    for draft in drafts:
        rendered = generator.render_draft(draft)
        validation = validate_challenge(
            rendered, 0, config.settings.max_image_bytes
        )
        assert validation.challenge is not None, validation.error


def test_seed_challenges_stores_drafts_without_images_and_dedupes():
    stored = challenge_store.seed_challenges([OCR_DRAFT])
    assert len(stored) == 1
    seed = stored[0]
    assert seed["id"].startswith("seed_")
    assert seed["answer"] == "INV-2841"
    assert seed["visual_data"] == OCR_DRAFT["visual_data"]
    assert "image" not in seed

    challenge_store.seed_challenges([OCR_DRAFT])
    assert challenge_store.count_seeds() == 1


def test_ensure_seed_data_is_lazy_and_only_seeds_once():
    assert challenge_store.ensure_seed_data() == 10
    assert challenge_store.ensure_seed_data() == 0
    assert challenge_store.count_seeds() == 10


def test_render_all_materializes_every_stored_seed():
    challenge_store.ensure_seed_data()
    rendered = challenge_store.render_all()
    assert len(rendered) == 10
    assert all(challenge["image"]["width"] == 1024 for challenge in rendered)
    assert len({challenge["image"]["data"] for challenge in rendered}) == 10


def test_reset_to_defaults_discards_custom_seeds():
    challenge_store.seed_challenges([OCR_DRAFT], replace=True)
    assert challenge_store.count_seeds() == 1

    assert challenge_store.reset_to_defaults() == 10
    assert challenge_store.count_seeds() == 10
    assert all(
        seed["origin"] == "default" for seed in challenge_store.list_seeds()
    )


def test_public_seed_does_not_expose_internal_json_columns():
    seed = challenge_store.seed_challenges([OCR_DRAFT])[0]
    public = challenge_store.public_seed(seed)
    assert "answer_json" not in public
    assert "visual_data_json" not in public
    assert public["answer"] == "INV-2841"
