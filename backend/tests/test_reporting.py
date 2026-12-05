from app.reporting import (
    PLACEHOLDER_IMAGE,
    build_comparison,
    build_overview,
    build_report,
    result_to_api,
    run_to_api,
)

from mock_data import (
    TINY_PNG_BASE64,
    make_failure,
    make_result,
    make_run,
)


def test_run_to_api_prefers_macro_accuracy_and_reports_progress():
    run = make_run(
        total_challenges=4,
        completed=3,
        macro_accuracy=72.5,
        micro_accuracy=60.0,
        infrastructure_failures=1,
    )
    payload = run_to_api(run)
    assert payload["accuracy"] == 72.5
    assert payload["challenge_count"] == 4
    assert payload["completed_challenges"] == 3
    assert payload["remaining_challenges"] == 1
    assert payload["execution_failures"] == 1
    assert payload["correct"] == 1
    assert payload["incorrect"] == 1


def test_run_to_api_falls_back_to_micro_accuracy():
    run = make_run(macro_accuracy=None, micro_accuracy=42.0)
    assert run_to_api(run)["accuracy"] == 42.0


def test_run_to_api_falls_back_to_created_at_and_live_mode():
    run = make_run(started_at=None, execution_mode=None)
    payload = run_to_api(run)
    assert payload["started_at"] == run["created_at"]
    assert payload["execution_mode"] == "live"
    assert payload["remaining_challenges"] >= 0


def test_result_to_api_builds_image_preview_and_filters_metadata():
    result = make_result(
        inference_metadata={
            "prompt_tokens": 10,
            "done_reason": "stop",
            "done": True,
            "duration": 1.5,
            "nested": {"ignored": 1},
            "none": None,
        },
        attempts=[{"attempt": 1, "status": "success"}],
    )
    payload = result_to_api(result)
    assert payload["image_preview"] == f"data:image/png;base64,{TINY_PNG_BASE64}"
    assert payload["inference_metadata"] == {
        "prompt_tokens": 10,
        "done_reason": "stop",
        "done": True,
        "duration": 1.5,
        "attempts": 1,
    }
    assert payload["attempts"] == 1
    assert payload["expected_answer"] == "Beta"


def test_result_to_api_uses_placeholder_without_image():
    result = make_result(image_data=None, model_response=None)
    payload = result_to_api(result)
    assert payload["image_preview"] == PLACEHOLDER_IMAGE
    assert payload["model_response"] == ""


def test_build_report_excludes_pending_and_aggregates_only_scored_results():
    run = make_run(total_challenges=4, duration_ms=2000)
    results = [
        make_result(
            0,
            correct=True,
            domain="chart_reasoning",
            difficulty="easy",
            latency_ms=500,
        ),
        make_result(
            1,
            correct=False,
            domain="ocr",
            difficulty="medium",
            latency_ms=1500,
        ),
        make_failure(2, domain="ocr", difficulty="hard"),
        make_result(
            3,
            status="pending",
            correct=None,
            normalized_answer=None,
            latency_ms=None,
        ),
    ]
    report = build_report(run, results)

    assert report["run_id"] == run["id"]
    assert report["is_demo"] is False
    assert report["model_digest"] == "sha256:llava"
    assert len(report["results"]) == 3

    summary = report["summary"]
    assert summary["evaluated"] == 2
    assert summary["correct"] == 1
    assert summary["incorrect"] == 1
    assert summary["infrastructure_failures"] == 1
    assert summary["challenge_count"] == 4
    assert summary["domains_covered"] == 2
    assert summary["micro_accuracy"] == 50.0
    assert summary["macro_accuracy"] == 50.0
    assert summary["average_latency_ms"] == 1000.0

    domains = {item["label"]: item for item in report["domain_scores"]}
    assert domains["chart_reasoning"]["value"] == 100.0
    assert domains["ocr"]["value"] == 0.0
    assert domains["ocr"]["total"] == 1
    assert domains["pattern_recognition"]["value"] is None

    difficulties = {item["label"]: item for item in report["difficulty_scores"]}
    assert difficulties["easy"]["value"] == 100.0
    assert difficulties["medium"]["value"] == 0.0
    assert difficulties["hard"]["value"] is None

    assert len(report["heatmap"]) == 15
    assert len(report["latency_distribution"]) == 5
    assert report["performance"]["total_execution_time_ms"] == 2000
    assert report["performance"]["min_latency_ms"] == 500.0


def test_build_report_with_no_results_is_safe():
    run = make_run(total_challenges=0, macro_accuracy=None, micro_accuracy=None)
    report = build_report(run, [])
    assert report["summary"]["macro_accuracy"] is None
    assert report["summary"]["evaluated"] == 0
    assert report["results"] == []
    assert all(item["value"] is None for item in report["domain_scores"])


def test_overview_combines_only_completed_and_partial_runs():
    completed = make_run(
        "run_completed",
        status="completed",
        macro_accuracy=100.0,
        evaluated=1,
        total_challenges=1,
        model_digest="sha:completed",
    )
    partial = make_run(
        "run_partial",
        status="partial",
        macro_accuracy=50.0,
        evaluated=1,
        total_challenges=2,
        completed=1,
        model_digest="sha:partial",
    )
    failed = make_run(
        "run_failed",
        status="failed",
        macro_accuracy=None,
        evaluated=0,
        total_challenges=1,
        model_digest="sha:failed",
    )
    queued = make_run(
        "run_queued",
        status="queued",
        macro_accuracy=None,
        evaluated=0,
        total_challenges=3,
        model_digest="sha:queued",
    )
    runs = [completed, partial, failed, queued]
    results_by_run = {
        "run_completed": [make_result(0, correct=True, domain="chart_reasoning")],
        "run_partial": [
            make_result(0, correct=False, domain="ocr"),
            make_failure(1, domain="ocr"),
        ],
        "run_failed": [make_failure(0)],
        "run_queued": [],
    }

    overview = build_overview(runs, results_by_run)
    assert overview["total_runs"] == 4
    assert overview["total_challenges"] == 7
    assert overview["models_evaluated"] == 2
    assert overview["average_score"] == 75.0
    assert len(overview["recent_runs"]) == 4
    assert [item["label"] for item in overview["recent_activity"]] == [
        "Evaluation completed",
        "Evaluation partial",
        "Evaluation failed",
        "Evaluation queued",
    ]
    domain_labels = {item["label"]: item["value"] for item in overview["domain_scores"]}
    assert domain_labels["Chart reasoning"] == 100.0
    assert domain_labels["OCR"] == 0.0
    assert domain_labels["Pattern recognition"] is None


def test_empty_overview_is_safe():
    overview = build_overview([], {})
    assert overview["total_runs"] == 0
    assert overview["total_challenges"] == 0
    assert overview["models_evaluated"] == 0
    assert overview["average_score"] is None
    assert overview["recent_runs"] == []
    assert overview["recent_activity"] == []
    assert all(item["value"] is None for item in overview["domain_scores"])


def test_comparison_without_completed_runs_is_empty():
    comparison = build_comparison([make_run(status="partial")], {})
    assert comparison == {"runs": [], "disagreements": [], "is_demo": False}


def test_comparison_puts_the_comparable_pair_first():
    comparable_a = make_run(
        "run_a", benchmark_fingerprint="same", settings_fingerprint="settings"
    )
    comparable_b = make_run(
        "run_b", benchmark_fingerprint="same", settings_fingerprint="settings"
    )
    other = make_run(
        "run_x", benchmark_fingerprint="different", settings_fingerprint="settings"
    )
    comparison = build_comparison([other, comparable_a, comparable_b], {})
    assert [run["id"] for run in comparison["runs"]] == [
        "run_a",
        "run_b",
        "run_x",
    ]
    assert comparison["runs"][0]["benchmark_fingerprint"] == "same"


def test_comparison_honours_explicit_run_selection():
    first = make_run("run_a", benchmark_fingerprint="a", settings_fingerprint="s")
    second = make_run("run_b", benchmark_fingerprint="b", settings_fingerprint="s")
    third = make_run("run_c", benchmark_fingerprint="a", settings_fingerprint="s")
    comparison = build_comparison(
        [first, second, third], {}, run_a="run_a", run_b="run_b"
    )
    assert [run["id"] for run in comparison["runs"]][:2] == ["run_a", "run_b"]


def test_comparison_reports_disagreements_and_expected_answer():
    first = make_run("run_a", benchmark_fingerprint="same", settings_fingerprint="s")
    second = make_run("run_b", benchmark_fingerprint="same", settings_fingerprint="s")
    results_by_run = {
        "run_a": [
            make_result(
                0,
                run_id="run_a",
                challenge_fingerprint="fp-0",
                correct=True,
                normalized_answer="beta",
                model_response="Beta",
            )
        ],
        "run_b": [
            make_result(
                0,
                run_id="run_b",
                challenge_fingerprint="fp-0",
                correct=False,
                normalized_answer="gamma",
                model_response="Gamma",
            )
        ],
    }
    comparison = build_comparison([first, second], results_by_run)
    assert len(comparison["disagreements"]) == 1
    disagreement = comparison["disagreements"][0]
    assert disagreement["challenge_id"] == "CH-001"
    assert disagreement["expected_answer"] == "Beta"
    assert disagreement["model_a_answer"] == "beta"
    assert disagreement["model_b_answer"] == "gamma"
    assert disagreement["model_a_correct"] is True
    assert disagreement["model_b_correct"] is False


def test_comparison_ignores_identical_results_and_unknown_challenges():
    first = make_run("run_a", benchmark_fingerprint="same", settings_fingerprint="s")
    second = make_run("run_b", benchmark_fingerprint="same", settings_fingerprint="s")
    results_by_run = {
        "run_a": [
            make_result(
                0,
                run_id="run_a",
                challenge_fingerprint="fp-0",
                correct=True,
                normalized_answer="beta",
            ),
            make_result(
                1,
                run_id="run_a",
                challenge_fingerprint="fp-only-a",
                correct=True,
            ),
        ],
        "run_b": [
            make_result(
                0,
                run_id="run_b",
                challenge_fingerprint="fp-0",
                correct=True,
                normalized_answer="beta",
            )
        ],
    }
    comparison = build_comparison([first, second], results_by_run)
    assert comparison["disagreements"] == []


def test_comparison_excludes_unscored_failures():
    first = make_run("run_a", benchmark_fingerprint="same", settings_fingerprint="s")
    second = make_run("run_b", benchmark_fingerprint="same", settings_fingerprint="s")
    results_by_run = {
        "run_a": [make_failure(0, run_id="run_a", challenge_fingerprint="fp-0")],
        "run_b": [make_result(0, run_id="run_b", challenge_fingerprint="fp-0")],
    }
    assert build_comparison([first, second], results_by_run)["disagreements"] == []


def test_comparison_uses_safe_answer_fallbacks():
    first = make_run("run_a", benchmark_fingerprint="same", settings_fingerprint="s")
    second = make_run("run_b", benchmark_fingerprint="same", settings_fingerprint="s")
    long_answer = "x" * 300
    results_by_run = {
        "run_a": [
            make_result(
                0,
                run_id="run_a",
                challenge_fingerprint="fp-0",
                correct=False,
                normalized_answer=None,
                model_response="",
            )
        ],
        "run_b": [
            make_result(
                0,
                run_id="run_b",
                challenge_fingerprint="fp-0",
                correct=False,
                normalized_answer=None,
                model_response=long_answer,
            )
        ],
    }
    disagreement = build_comparison([first, second], results_by_run)["disagreements"][0]
    assert disagreement["model_a_answer"] == "(no answer)"
    assert disagreement["model_b_answer"] == long_answer[:160]


def test_comparison_scores_expose_domain_and_difficulty_maps():
    first = make_run("run_a", benchmark_fingerprint="same", settings_fingerprint="s")
    results_by_run = {
        "run_a": [make_result(0, run_id="run_a", correct=True, domain="ocr")]
    }
    comparison = build_comparison([first], results_by_run)
    run = comparison["runs"][0]
    assert run["domain_scores"]["ocr"] == 100.0
    assert run["domain_scores"]["chart_reasoning"] is None
    assert run["difficulty_scores"]["easy"] == 100.0
    assert run["difficulty_scores"]["hard"] is None
    assert run["macro_accuracy"] == 50.0
