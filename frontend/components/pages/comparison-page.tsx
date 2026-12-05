"use client";

import { useMemo, useState } from "react";
import {
  ArrowDown,
  ArrowUp,
  CircleAlert,
  GitCompareArrows,
} from "lucide-react";
import {
  EmptyState,
  ErrorState,
  LoadingState,
  PageHeading,
  Panel,
} from "@/components/ui/primitives";
import { useComparison } from "@/hooks/use-api";
import type { ChallengeDomain, Difficulty } from "@/lib/api/types";

const domainNames: Record<ChallengeDomain, string> = {
  chart_reasoning: "Chart reasoning",
  ocr: "OCR",
  object_recognition: "Object recognition",
  spatial_reasoning: "Spatial reasoning",
  pattern_recognition: "Pattern recognition",
};
const domains = Object.keys(domainNames) as ChallengeDomain[];
const difficulties: Difficulty[] = ["easy", "medium", "hard"];

export function ComparisonPage() {
  const query = useComparison();
  const runs = query.data?.runs ?? [];
  const [firstId, setFirstId] = useState("");
  const [secondId, setSecondId] = useState("");
  const first = runs.find((run) => run.id === firstId) ?? runs[0];
  const second =
    runs.find((run) => run.id === secondId && run.id !== first?.id) ??
    runs.find((run) => run.id !== first?.id);
  const fair = Boolean(
    first &&
    second &&
    first.benchmark_fingerprint === second.benchmark_fingerprint &&
    first.settings_fingerprint === second.settings_fingerprint,
  );
  const comparisonRows = useMemo(
    () => query.data?.disagreements ?? [],
    [query.data],
  );

  if (query.isLoading) return <LoadingState label="Loading comparison data" />;
  if (query.isError) return <ErrorState message={query.error.message} />;
  if (!runs.length)
    return (
      <>
        <PageHeading
          eyebrow="Analysis / Compare"
          title="Model comparison"
          description="Compare completed runs only when their challenge set and inference settings match."
        />
        <EmptyState
          title="No completed runs available"
          detail="Run evaluations on the same benchmark to compare model performance."
        />
      </>
    );

  return (
    <>
      <PageHeading
        eyebrow="Analysis / Compare"
        title="Model comparison"
        description="Compare run-level accuracy and latency, with benchmark equivalence surfaced before interpreting differences."
      />
      {query.data?.is_demo ? (
        <div className="mock-note" style={{ marginBottom: 14 }}>
          <CircleAlert size={14} />
          <span>
            <strong>Illustrative comparison fixture.</strong> These values and
            disagreements are not results from installed models.
          </span>
        </div>
      ) : null}
      {!second ? (
        <EmptyState
          title="Select two completed runs"
          detail="At least two model runs are required for comparison."
        />
      ) : (
        <>
          <div className="panel" style={{ marginBottom: 12 }}>
            <div className="panel-body field-grid">
              <div className="field">
                <label htmlFor="run-a">Run A</label>
                <select
                  id="run-a"
                  className="select"
                  value={first?.id ?? ""}
                  onChange={(event) => setFirstId(event.target.value)}
                >
                  {runs.map((run) => (
                    <option key={run.id} value={run.id}>
                      {run.model} · {run.id}
                    </option>
                  ))}
                </select>
              </div>
              <div className="field">
                <label htmlFor="run-b">Run B</label>
                <select
                  id="run-b"
                  className="select"
                  value={second.id}
                  onChange={(event) => setSecondId(event.target.value)}
                >
                  {runs
                    .filter((run) => run.id !== first?.id)
                    .map((run) => (
                      <option key={run.id} value={run.id}>
                        {run.model} · {run.id}
                      </option>
                    ))}
                </select>
              </div>
            </div>
          </div>

          {fair ? (
            <div className="callout" style={{ marginBottom: 12 }}>
              <strong>Equivalent benchmark and settings.</strong> Challenge
              fingerprints and inference settings match for these runs.
            </div>
          ) : (
            <div className="warning-callout" style={{ marginBottom: 12 }}>
              <strong>Not a fair comparison.</strong> These runs use different
              challenge fingerprints or inference settings. Side-by-side values
              are shown for inspection only; do not treat deltas as model
              differences.
            </div>
          )}

          <div className="stat-grid">
            <ComparisonStat
              label="Run A · Macro"
              value={`${first?.macro_accuracy.toFixed(1)}%`}
              note={first?.model ?? ""}
            />
            <ComparisonStat
              label="Run B · Macro"
              value={`${second.macro_accuracy.toFixed(1)}%`}
              note={second.model}
            />
            <ComparisonStat
              label="Run A · Micro"
              value={`${first?.micro_accuracy.toFixed(1)}%`}
              note="Overall accuracy"
            />
            <ComparisonStat
              label="Run B · Micro"
              value={`${second.micro_accuracy.toFixed(1)}%`}
              note="Overall accuracy"
            />
          </div>

          <Panel
            title="Run identity"
            subtitle="Version digests are part of the comparison context"
          >
            <div className="data-table-wrap">
              <table className="data-table">
                <thead>
                  <tr>
                    <th>Model</th>
                    <th>Digest</th>
                    <th>Macro</th>
                    <th>Micro</th>
                    <th>Avg latency</th>
                    <th>Benchmark</th>
                    <th>Settings</th>
                  </tr>
                </thead>
                <tbody>
                  {[first, second].map((run) => (
                    <tr key={run.id}>
                      <td>{run.model}</td>
                      <td className="mono">{run.digest}</td>
                      <td>{run.macro_accuracy.toFixed(1)}%</td>
                      <td>{run.micro_accuracy.toFixed(1)}%</td>
                      <td>{run.average_latency_ms.toLocaleString()} ms</td>
                      <td className="mono">{run.benchmark_fingerprint}</td>
                      <td className="mono">{run.settings_fingerprint}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </Panel>

          <div className="dashboard-grid" style={{ marginTop: 12 }}>
            <Panel
              title="Domain-wise accuracy"
              subtitle={
                fair
                  ? "Identical benchmark composition"
                  : "Raw scores only · not equivalent"
              }
            >
              <div className="data-table-wrap">
                <table className="data-table">
                  <thead>
                    <tr>
                      <th>Domain</th>
                      <th>{first?.model}</th>
                      <th>{second.model}</th>
                      {fair ? <th>Difference</th> : null}
                    </tr>
                  </thead>
                  <tbody>
                    {domains.map((domain) => {
                      const scoreA = first?.domain_scores[domain] ?? null;
                      const scoreB = second.domain_scores[domain] ?? null;
                      return (
                        <tr key={domain}>
                          <td>{domainNames[domain]}</td>
                          <td>{score(scoreA)}</td>
                          <td>{score(scoreB)}</td>
                          {fair ? <td>{difference(scoreA, scoreB)}</td> : null}
                        </tr>
                      );
                    })}
                  </tbody>
                </table>
              </div>
            </Panel>
            <Panel
              title="Difficulty-wise accuracy"
              subtitle="N/A when a run has no evaluated challenges"
            >
              <div className="data-table-wrap">
                <table className="data-table">
                  <thead>
                    <tr>
                      <th>Difficulty</th>
                      <th>{first?.model}</th>
                      <th>{second.model}</th>
                      {fair ? <th>Difference</th> : null}
                    </tr>
                  </thead>
                  <tbody>
                    {difficulties.map((difficulty) => {
                      const scoreA =
                        first?.difficulty_scores[difficulty] ?? null;
                      const scoreB =
                        second.difficulty_scores[difficulty] ?? null;
                      return (
                        <tr key={difficulty}>
                          <td>{difficulty}</td>
                          <td>{score(scoreA)}</td>
                          <td>{score(scoreB)}</td>
                          {fair ? <td>{difference(scoreA, scoreB)}</td> : null}
                        </tr>
                      );
                    })}
                  </tbody>
                </table>
              </div>
            </Panel>
          </div>

          <div style={{ marginTop: 12 }}>
            <Panel
              title="Challenge-level disagreements"
              subtitle={
                fair
                  ? "Examples where model answers differ"
                  : "Disagreements are not shown as equivalent across mismatched runs"
              }
            >
              {fair && comparisonRows.length ? (
                <div className="data-table-wrap">
                  <table className="data-table">
                    <thead>
                      <tr>
                        <th>Challenge</th>
                        <th>Domain</th>
                        <th>Expected</th>
                        <th>{first?.model}</th>
                        <th>{second.model}</th>
                        <th>Outcome</th>
                      </tr>
                    </thead>
                    <tbody>
                      {comparisonRows.map((row) => (
                        <tr key={row.challenge_id}>
                          <td className="mono">{row.challenge_id}</td>
                          <td>{domainNames[row.domain]}</td>
                          <td>{row.expected_answer}</td>
                          <td>{row.model_a_answer}</td>
                          <td>{row.model_b_answer}</td>
                          <td>
                            {row.model_a_correct === row.model_b_correct
                              ? "Same"
                              : row.model_a_correct
                                ? "A correct"
                                : "B correct"}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              ) : (
                <EmptyState
                  compact
                  title={
                    fair ? "No disagreements returned" : "Comparison blocked"
                  }
                  detail={
                    fair
                      ? "The backend has no per-challenge disagreement records for this pair."
                      : "Choose runs with matching benchmark and settings fingerprints to inspect disagreements."
                  }
                />
              )}
            </Panel>
          </div>
        </>
      )}
    </>
  );
}

function score(value: number | null) {
  return value === null ? "N/A" : `${value.toFixed(1)}%`;
}
function difference(a: number | null, b: number | null) {
  if (a === null || b === null) return "N/A";
  const delta = b - a;
  return (
    <span
      style={{
        color:
          delta > 0
            ? "var(--accent)"
            : delta < 0
              ? "var(--rust)"
              : "var(--muted)",
      }}
    >
      {delta > 0 ? (
        <ArrowUp size={12} />
      ) : delta < 0 ? (
        <ArrowDown size={12} />
      ) : (
        <GitCompareArrows size={12} />
      )}{" "}
      {Math.abs(delta).toFixed(1)} pp
    </span>
  );
}

function ComparisonStat({
  label,
  value,
  note,
}: {
  label: string;
  value: string;
  note: string;
}) {
  return (
    <div className="stat">
      <div className="stat-label">{label}</div>
      <div className="stat-value">{value}</div>
      <div className="stat-note">{note}</div>
    </div>
  );
}
