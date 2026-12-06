"""Downloadable report exports.

The API's existing report endpoints return the JSON projection used by the web
UI. This module adds two presentation helpers on top of that projection:

* attachment filenames/headers for browser downloads;
* a dependency-free Markdown renderer for sharing a report as plain text.

Nothing here changes the stored data; both formats are derived from
``build_report`` / ``build_batch_report`` at request time.
"""

from __future__ import annotations

import json
import re
from typing import Any

from .constants import DIFFICULTIES, DIFFICULTY_LABELS, DOMAIN_LABELS, DOMAINS
from .utils import utc_now_iso


def _slugify(value: str) -> str:
    slug = re.sub(r"[^A-Za-z0-9._-]+", "-", value.strip())
    return slug.strip("-._") or "report"


def run_export_filename(report: dict[str, Any], extension: str) -> str:
    model = _slugify(str(report.get("model") or "model"))
    run_id = _slugify(str(report.get("run_id") or "run"))
    return f"visbench-{model}-{run_id}.{extension}"


def batch_export_filename(
    batch_report: dict[str, Any], extension: str
) -> str:
    batch = batch_report.get("batch") or {}
    batch_id = _slugify(str(batch.get("batch_id") or batch.get("id") or "batch"))
    return f"visbench-{batch_id}.{extension}"


def attachment_headers(filename: str) -> dict[str, str]:
    return {
        "Content-Disposition": f'attachment; filename="{filename}"',
        "Cache-Control": "no-store",
    }


def _heading(level: int, text: str) -> str:
    return f"{'#' * level} {text}"


def _cell(value: Any) -> str:
    if value is None:
        return "N/A"
    if isinstance(value, bool):
        text = "true" if value else "false"
    else:
        text = str(value)
    text = text.replace("|", "\\|")
    text = re.sub(r"\r\n?|\n", "<br>", text)
    return text.strip() or "N/A"


def _table(headers: list[str], rows: list[list[Any]]) -> str:
    lines = [
        "| " + " | ".join(_cell(header) for header in headers) + " |",
        "| " + " | ".join("---" for _ in headers) + " |",
    ]
    for row in rows:
        lines.append("| " + " | ".join(_cell(value) for value in row) + " |")
    return "\n".join(lines)


def _percent(value: Any) -> str:
    if value is None:
        return "N/A"
    return f"{float(value):.1f}%"


def _latency(value: Any) -> str:
    if value is None:
        return "N/A"
    return f"{int(round(float(value))):,} ms"


def _blockquote(text: Any) -> str:
    lines = str(text).splitlines() or [""]
    return "\n".join(f"> {line}" if line else ">" for line in lines)


def _fence(text: str, language: str = "text") -> str:
    longest = max((len(match) for match in re.findall(r"`+", text)), default=0)
    fence = "`" * max(3, longest + 1)
    return f"{fence}{language}\n{text}\n{fence}"


def _verdict(result: dict[str, Any]) -> str:
    status = result.get("status")
    if status == "infrastructure_failure":
        return "Infrastructure failure"
    if status == "model_answer_failure":
        return "Model answer failure"
    return "Correct" if result.get("correct") else "Incorrect"


def _metadata_table(report: dict[str, Any], generated_at: str) -> str:
    rows: list[list[Any]] = [
        ["Run", f"`{report.get('run_id')}`"],
        ["Model", f"`{report.get('model')}`"],
        ["Model digest", f"`{report.get('model_digest')}`"],
        ["Status", report.get("status")],
        ["Generated", generated_at],
        ["Started", report.get("started_at")],
        ["Finished", report.get("finished_at")],
    ]
    if report.get("error_message"):
        rows.append(["Error", report["error_message"]])
    rows.extend(
        [
            ["Ollama version", report.get("ollama_version")],
            ["Benchmark fingerprint", f"`{report.get('benchmark_fingerprint')}`"],
            ["Settings fingerprint", f"`{report.get('settings_fingerprint')}`"],
        ]
    )
    return _table(["Field", "Value"], rows)


def _run_sections(report: dict[str, Any], level: int) -> str:
    summary = report.get("summary") or {}
    performance = report.get("performance") or {}
    settings = report.get("settings") or {}
    sections: list[str] = []

    sections.append(_heading(level, "Summary"))
    sections.append(
        _table(
            ["Metric", "Value"],
            [
                ["Macro accuracy", _percent(summary.get("macro_accuracy"))],
                ["Micro accuracy", _percent(summary.get("micro_accuracy"))],
                ["Evaluated", summary.get("evaluated")],
                ["Correct", summary.get("correct")],
                ["Incorrect", summary.get("incorrect")],
                ["Infrastructure failures", summary.get("infrastructure_failures")],
                ["Average latency", _latency(summary.get("average_latency_ms"))],
                ["Challenge count", summary.get("challenge_count")],
                ["Domains covered", summary.get("domains_covered")],
            ],
        )
    )

    sections.append(_heading(level, "Domain accuracy"))
    sections.append(
        _table(
            ["Domain", "Accuracy", "Correct", "Total"],
            [
                [
                    DOMAIN_LABELS.get(item.get("label"), item.get("label")),
                    _percent(item.get("value")),
                    item.get("correct"),
                    item.get("total"),
                ]
                for item in report.get("domain_scores") or []
            ],
        )
    )

    sections.append(_heading(level, "Difficulty accuracy"))
    sections.append(
        _table(
            ["Difficulty", "Accuracy", "Correct", "Total"],
            [
                [
                    DIFFICULTY_LABELS.get(item.get("label"), item.get("label")),
                    _percent(item.get("value")),
                    item.get("correct"),
                    item.get("total"),
                ]
                for item in report.get("difficulty_scores") or []
            ],
        )
    )

    heatmap = report.get("heatmap") or []
    sections.append(_heading(level, "Domain x difficulty"))
    sections.append(
        _table(
            ["Domain", *[DIFFICULTY_LABELS[item] for item in DIFFICULTIES]],
            [
                [
                    DOMAIN_LABELS.get(domain, domain),
                    *[
                        _percent(
                            next(
                                (
                                    cell.get("accuracy")
                                    for cell in heatmap
                                    if cell.get("domain") == domain
                                    and cell.get("difficulty") == difficulty
                                ),
                                None,
                            )
                        )
                        for difficulty in DIFFICULTIES
                    ],
                ]
                for domain in DOMAINS
            ],
        )
    )

    distribution = report.get("latency_distribution") or []
    sections.append(_heading(level, "Latency distribution"))
    if distribution:
        sections.append(
            _table(
                ["Bucket", "Count"],
                [[item.get("range"), item.get("count")] for item in distribution],
            )
        )
    else:
        sections.append("_No latency data available._")

    sections.append(_heading(level, "Performance"))
    sections.append(
        _table(
            ["Metric", "Value"],
            [
                ["Average", _latency(performance.get("average_latency_ms"))],
                ["Median", _latency(performance.get("median_latency_ms"))],
                ["Minimum", _latency(performance.get("min_latency_ms"))],
                ["Maximum", _latency(performance.get("max_latency_ms"))],
                [
                    "Total execution time",
                    _latency(performance.get("total_execution_time_ms")),
                ],
            ],
        )
    )
    per_domain = performance.get("per_domain_latency_ms") or {}
    if per_domain:
        sections.append(
            _table(
                ["Domain", "Average latency"],
                [
                    [
                        DOMAIN_LABELS.get(domain, domain),
                        _latency(value),
                    ]
                    for domain, value in per_domain.items()
                ],
            )
        )

    sections.append(_heading(level, "Settings"))
    sections.append(_fence(json.dumps(settings, indent=2, sort_keys=True), "json"))

    sections.append(_heading(level, "Challenges"))
    results = report.get("results") or []
    if not results:
        sections.append("_No challenge results were returned._")
    for index, result in enumerate(results, start=1):
        sections.append(
            _heading(
                level + 1,
                f"{index}. `{result.get('challenge_id')}` - {_verdict(result)}",
            )
        )
        sections.append(
            _table(
                ["Field", "Value"],
                [
                    [
                        "Domain",
                        DOMAIN_LABELS.get(
                            result.get("domain"), result.get("domain")
                        ),
                    ],
                    [
                        "Difficulty",
                        DIFFICULTY_LABELS.get(
                            result.get("difficulty"), result.get("difficulty")
                        ),
                    ],
                    ["Expected answer", result.get("expected_answer")],
                    ["Normalized answer", result.get("normalized_answer")],
                    ["Result", _verdict(result)],
                    ["Latency", _latency(result.get("latency_ms"))],
                    ["Status", result.get("status")],
                ],
            )
        )
        sections.append("**Question**")
        sections.append("")
        sections.append(_blockquote(result.get("question")))
        sections.append("")
        sections.append("**Raw model response**")
        sections.append("")
        response = result.get("model_response") or "No response received."
        sections.append(_fence(response))
        if result.get("failure_reason"):
            sections.append("")
            sections.append(f"**Failure reason:** {result['failure_reason']}")
        sections.append("")

    return "\n\n".join(sections).rstrip() + "\n"


def render_run_markdown(
    report: dict[str, Any], *, generated_at: str | None = None
) -> str:
    generated = generated_at or utc_now_iso()
    header = [
        "# VisBench evaluation report",
        "",
        _metadata_table(report, generated),
        "",
    ]
    return "\n".join(header) + "\n" + _run_sections(report, 2)


def render_batch_markdown(
    batch_report: dict[str, Any], *, generated_at: str | None = None
) -> str:
    generated = generated_at or utc_now_iso()
    batch = batch_report.get("batch") or {}
    reports = batch_report.get("reports") or []
    sections: list[str] = [
        "# VisBench batch report",
        "",
        _table(
            ["Field", "Value"],
            [
                ["Batch", f"`{batch.get('batch_id') or batch.get('id')}`"],
                ["Status", batch.get("status")],
                ["Challenges", batch.get("challenge_count")],
                ["Challenge source", batch.get("challenges_source")],
                ["Created", batch.get("created_at")],
                ["Generated", generated],
            ],
        ),
        "",
        _heading(2, "Model comparison"),
        "",
        _table(
            [
                "Model",
                "Status",
                "Macro",
                "Micro",
                "Evaluated",
                "Correct",
                "Failures",
                "Avg latency",
            ],
            [
                [
                    report.get("model"),
                    report.get("status"),
                    _percent((report.get("summary") or {}).get("macro_accuracy")),
                    _percent((report.get("summary") or {}).get("micro_accuracy")),
                    (report.get("summary") or {}).get("evaluated"),
                    (report.get("summary") or {}).get("correct"),
                    (report.get("summary") or {}).get(
                        "infrastructure_failures"
                    ),
                    _latency(
                        (report.get("summary") or {}).get("average_latency_ms")
                    ),
                ]
                for report in reports
            ],
        ),
    ]

    for report in reports:
        sections.append("")
        sections.append(
            _heading(
                2,
                f"{report.get('model')} (`{report.get('run_id')}`)",
            )
        )
        sections.append("")
        sections.append(_run_sections(report, 3))

    return "\n".join(sections).rstrip() + "\n"
