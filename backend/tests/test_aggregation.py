from app.aggregation import aggregate_results, derive_status


def result(
    *,
    domain="chart_reasoning",
    difficulty="easy",
    correct=True,
    latency_ms=1000,
    status="evaluated",
):
    return {
        "domain": domain,
        "difficulty": difficulty,
        "correct": correct,
        "latency_ms": latency_ms,
        "status": status,
    }


def test_micro_and_macro_average():
    results = [
        result(domain="chart_reasoning", difficulty="easy", correct=True),
        result(domain="chart_reasoning", difficulty="medium", correct=False),
        result(domain="ocr", difficulty="easy", correct=True),
        result(domain="spatial_reasoning", difficulty="hard", correct=False),
    ]
    aggregation = aggregate_results(results)
    assert aggregation["evaluated"] == 4
    assert aggregation["correct"] == 2
    assert aggregation["micro_accuracy"] == 50.0
    assert aggregation["domain_scores"]["chart_reasoning"]["accuracy"] == 50.0
    assert aggregation["domain_scores"]["ocr"]["accuracy"] == 100.0
    assert aggregation["domain_scores"]["spatial_reasoning"]["accuracy"] == 0.0
    assert aggregation["macro_accuracy"] == 50.0
    assert aggregation["domains_covered"] == 3


def test_untested_domains_are_na():
    aggregation = aggregate_results([result(domain="ocr", correct=True)])
    assert aggregation["domain_scores"]["ocr"]["accuracy"] == 100.0
    assert aggregation["domain_scores"]["pattern_recognition"]["accuracy"] is None
    assert aggregation["domain_scores"]["pattern_recognition"]["total"] == 0
    assert aggregation["macro_accuracy"] == 100.0


def test_infrastructure_failures_are_excluded_from_denominator():
    results = [
        result(domain="ocr", correct=True),
        result(domain="ocr", correct=False),
        result(domain="ocr", correct=None, status="infrastructure_failure"),
    ]
    aggregation = aggregate_results(results)
    assert aggregation["evaluated"] == 2
    assert aggregation["infrastructure_failures"] == 1
    assert aggregation["micro_accuracy"] == 50.0
    assert aggregation["domain_scores"]["ocr"]["total"] == 2


def test_unparseable_model_answer_counts_as_incorrect():
    results = [
        result(domain="ocr", correct=False, status="model_answer_failure"),
        result(domain="ocr", correct=True),
    ]
    aggregation = aggregate_results(results)
    assert aggregation["evaluated"] == 2
    assert aggregation["incorrect"] == 1
    assert aggregation["micro_accuracy"] == 50.0


def test_empty_input_has_no_accuracy():
    aggregation = aggregate_results([])
    assert aggregation["evaluated"] == 0
    assert aggregation["macro_accuracy"] is None
    assert aggregation["micro_accuracy"] is None
    assert aggregation["domains_covered"] == 0


def test_heatmap_empty_combinations_are_na():
    aggregation = aggregate_results(
        [result(domain="ocr", difficulty="hard", correct=True)]
    )
    cell = next(
        item
        for item in aggregation["heatmap"]
        if item["domain"] == "ocr" and item["difficulty"] == "hard"
    )
    empty = next(
        item
        for item in aggregation["heatmap"]
        if item["domain"] == "ocr" and item["difficulty"] == "easy"
    )
    assert cell["accuracy"] == 100.0
    assert empty["accuracy"] is None


def test_latency_stats_and_distribution():
    aggregation = aggregate_results(
        [
            result(latency_ms=500),
            result(latency_ms=1500),
            result(latency_ms=2500),
            result(latency_ms=5000),
        ]
    )
    stats = aggregation["latency_stats"]
    assert stats["average_latency_ms"] == 2375.0
    assert stats["min_latency_ms"] == 500.0
    assert stats["max_latency_ms"] == 5000.0
    distribution = {
        bucket["range"]: bucket["count"]
        for bucket in aggregation["latency_distribution"]
    }
    assert distribution["< 1s"] == 1
    assert distribution["1–2s"] == 1
    assert distribution["2–3s"] == 1
    assert distribution["4s+"] == 1


def test_run_status_derivation():
    assert derive_status(2, [result(), {"status": "pending"}]) == "running"
    assert derive_status(1, [result()]) == "completed"
    assert (
        derive_status(
            2,
            [result(), result(correct=None, status="infrastructure_failure")],
        )
        == "partial"
    )
    assert (
        derive_status(
            1, [result(correct=None, status="infrastructure_failure")]
        )
        == "failed"
    )
