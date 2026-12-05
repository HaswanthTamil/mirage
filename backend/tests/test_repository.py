import json

from app import repository
from app.db import db

from mock_data import make_failure, make_result, make_run


def seed(run=None, results=None):
    run = run or make_run()
    results = results if results is not None else [make_result(0), make_result(1)]
    repository.create_run(run, results)
    return run, results


def test_create_and_read_run_round_trip():
    run, _ = seed()
    stored = repository.get_run(run["id"])
    assert stored is not None
    assert stored["id"] == run["id"]
    assert stored["model"] == "llava:latest"
    assert stored["settings"] == {"temperature": 0, "timeout_seconds": 120, "concurrency": 1}
    assert stored["macro_accuracy"] == 50.0


def test_create_and_read_results_decodes_json_and_booleans():
    run, _ = seed()
    results = repository.get_results(run["id"])
    assert len(results) == 2
    first = results[0]
    assert first["expected_answer"] == "Beta"
    assert first["inference_metadata"] == {
        "prompt_tokens": 10,
        "generated_tokens": 1,
    }
    assert first["attempts"] == []
    assert first["correct"] is True


def test_boolean_correct_false_survives_round_trip():
    run = make_run(run_id="run_false")
    repository.create_run(
        run, [make_result(0, correct=False, score=0, normalized_answer="wrong")]
    )
    stored = repository.get_results(run["id"])[0]
    assert stored["correct"] is False


def test_list_runs_orders_newest_first_and_honours_limit():
    repository.create_run(
        make_run("run_old", created_at="2026-01-01T00:00:00+00:00"), []
    )
    repository.create_run(
        make_run("run_new", created_at="2026-01-02T00:00:00+00:00"), []
    )
    repository.create_run(
        make_run("run_mid", created_at="2026-01-01T12:00:00+00:00"), []
    )
    assert [run["id"] for run in repository.list_runs()] == [
        "run_new",
        "run_mid",
        "run_old",
    ]
    assert [run["id"] for run in repository.list_runs(limit=2)] == [
        "run_new",
        "run_mid",
    ]


def test_update_run_only_persists_known_fields():
    run, _ = seed()
    repository.update_run(
        run["id"],
        status="partial",
        evaluated=1,
        not_a_real_column="ignored",
    )
    stored = repository.get_run(run["id"])
    assert stored is not None
    assert stored["status"] == "partial"
    assert stored["evaluated"] == 1


def test_update_run_with_no_known_fields_is_a_noop():
    run, _ = seed()
    repository.update_run(run["id"], not_a_real_column="ignored")
    stored = repository.get_run(run["id"])
    assert stored is not None
    assert stored["status"] == "completed"


def test_update_result_only_persists_known_fields():
    run, _ = seed()
    repository.update_result(
        run["id"],
        0,
        model_response="Gamma",
        normalized_answer="gamma",
        correct=0,
        score=0,
        status="evaluated",
        not_a_real_column="ignored",
    )
    stored = repository.get_results(run["id"])[0]
    assert stored["model_response"] == "Gamma"
    assert stored["normalized_answer"] == "gamma"
    assert stored["correct"] is False


def test_pending_results_filter_and_ordering():
    run = make_run(run_id="run_pending", status="running")
    repository.create_run(
        run,
        [
            make_result(2, status="pending", correct=None, normalized_answer=None),
            make_result(0, status="pending", correct=None, normalized_answer=None),
            make_result(1, status="evaluated"),
        ],
    )
    pending = repository.get_pending_results(run["id"])
    assert [item["challenge_index"] for item in pending] == [0, 2]


def test_retryable_results_only_include_inference_failures_with_images():
    run = make_run(run_id="run_retry", status="failed")
    repository.create_run(
        run,
        [
            make_result(0, status="evaluated"),
            make_failure(1),
            make_failure(
                2,
                failure_kind="input",
                failure_reason="Input failure: bad challenge",
                image_data=None,
            ),
            make_result(
                3,
                status="infrastructure_failure",
                failure_kind="inference",
                failure_reason="timeout",
                correct=None,
                image_data=None,
            ),
            make_result(
                4,
                status="model_answer_failure",
                failure_kind="model_answer",
                correct=False,
            ),
        ],
    )
    retryable = repository.get_retryable_results(run["id"])
    assert [item["challenge_index"] for item in retryable] == [1]
    assert retryable[0]["failure_kind"] == "inference"


def test_missing_run_returns_none_and_empty_results():
    assert repository.get_run("run_missing") is None
    assert repository.get_results("run_missing") == []
    assert repository.get_pending_results("run_missing") == []
    assert repository.get_retryable_results("run_missing") == []


def test_malformed_stored_json_falls_back_to_safe_defaults():
    run = make_run(run_id="run_bad_json")
    repository.create_run(run, [make_result(0)])
    with db() as conn:
        conn.execute(
            "UPDATE runs SET settings_json = ? WHERE id = ?", ("{not json", run["id"])
        )
        conn.execute(
            "UPDATE results SET expected_answer_json = ?, "
            "inference_metadata_json = ?, attempts_json = ? WHERE run_id = ?",
            ("{not json", "[]", "{not json", run["id"]),
        )
    stored_run = repository.get_run(run["id"])
    assert stored_run is not None
    assert stored_run["settings"] == {}
    stored_result = repository.get_results(run["id"])[0]
    assert stored_result["expected_answer"] is None
    # A JSON list where an object was expected is still decoded as a list; the
    # reporting layer tolerates that. Only genuinely invalid JSON falls back.
    assert stored_result["inference_metadata"] == []
    assert stored_result["attempts"] == []


def test_settings_json_is_derived_from_settings_override():
    run = make_run(
        run_id="run_settings",
        settings={"temperature": 0.5, "timeout_seconds": 30, "concurrency": 1},
    )
    repository.create_run(run, [])
    stored = repository.get_run(run["id"])
    assert stored is not None
    assert stored["settings"]["temperature"] == 0.5
    assert stored["settings_json"] == json.dumps(
        {"temperature": 0.5, "timeout_seconds": 30, "concurrency": 1}
    )
