"use client";

import Link from "next/link";
import Image from "next/image";
import { useState } from "react";
import { ArrowLeft, CircleAlert, Clock3, Gauge, Target } from "lucide-react";
import {
  CapabilityRadar,
  DifficultyChart,
  DomainBarChart,
  LatencyChart,
} from "@/components/charts/analytics-charts";
import { ReportActions } from "@/components/report-actions";
import {
  EmptyState,
  ErrorState,
  LoadingState,
  PageHeading,
  Panel,
  StatusBadge,
} from "@/components/ui/primitives";
import { useReport } from "@/hooks/use-api";
import type {
  ChallengeDomain,
  ChallengeResult,
  Difficulty,
  EvaluationReport,
  MetricPoint,
} from "@/lib/api/types";

const domainNames: Record<ChallengeDomain, string> = {
  chart_reasoning: "Chart reasoning",
  ocr: "OCR",
  object_recognition: "Object recognition",
  spatial_reasoning: "Spatial reasoning",
  pattern_recognition: "Pattern recognition",
};
const difficultyNames: Record<Difficulty, string> = {
  easy: "Easy",
  medium: "Medium",
  hard: "Hard",
};
const allDomains = Object.keys(domainNames) as ChallengeDomain[];
const allDifficulties = Object.keys(difficultyNames) as Difficulty[];

export function EvaluationReportPage({ id }: { id: string }) {
  const query = useReport(id);

  if (query.isLoading)
    return <LoadingState label="Loading evaluation report" />;
  if (query.isError || !query.data)
    return (
      <div className="stack">
        <ErrorState message={query.error?.message ?? "Report not found."} />
        <Link className="button" href="/evaluations">
          <ArrowLeft size={14} /> Back to evaluations
        </Link>
      </div>
    );

  return <EvaluationReportView report={query.data} />;
}

export function EvaluationReportView({
  report,
  embedded = false,
}: {
  report: EvaluationReport;
  embedded?: boolean;
}) {
  const [selectedId, setSelectedId] = useState("");
  const selected =
    report.results.find((item) => item.challenge_id === selectedId) ??
    report.results[0];

  const domainScores: MetricPoint[] = allDomains.map((domain) => ({
    label: domainNames[domain],
    value:
      report.domain_scores.find(
        (item) => item.label === domain || item.label === domainNames[domain],
      )?.value ?? null,
  }));
  const difficultyScores: MetricPoint[] = allDifficulties.map((difficulty) => ({
    label: difficultyNames[difficulty],
    value:
      report.difficulty_scores.find(
        (item) => item.label.toLowerCase() === difficulty,
      )?.value ?? null,
  }));

  return (
    <>
      {embedded ? null : (
        <PageHeading
          eyebrow={`Report / ${report.run_id}`}
          title={`${report.model} evaluation`}
          description={`Model digest: ${report.model_digest}`}
          actions={
            <>
              <ReportActions runId={report.run_id} />
              <StatusBadge status={report.status} />
              <Link className="button" href="/evaluations">
                <ArrowLeft size={14} /> Runs
              </Link>
            </>
          }
        />
      )}
      {report.is_demo ? (
        <div className="mock-note" style={{ marginBottom: 14 }}>
          <CircleAlert size={14} />
          <span>
            <strong>Illustrative example data.</strong> These metrics and
            challenge responses are fixtures for previewing the report UI; they
            are not results from an installed model.
          </span>
        </div>
      ) : null}

      <div className="stat-grid">
        <ReportStat
          icon={<Target size={14} />}
          label="Macro accuracy"
          value={percent(report.summary.macro_accuracy)}
          note="Domain-balanced"
        />
        <ReportStat
          icon={<Gauge size={14} />}
          label="Micro accuracy"
          value={percent(report.summary.micro_accuracy)}
          note="Overall evaluated answers"
        />
        <ReportStat
          icon={<Target size={14} />}
          label="Evaluated"
          value={report.summary.evaluated.toLocaleString()}
          note={`${report.summary.correct} correct · ${report.summary.incorrect} incorrect`}
        />
        <ReportStat
          icon={<CircleAlert size={14} />}
          label="Execution failures"
          value={report.summary.infrastructure_failures.toLocaleString()}
          note={`${report.summary.domains_covered} domains covered`}
        />
        <ReportStat
          icon={<Clock3 size={14} />}
          label="Average latency"
          value={
            report.summary.average_latency_ms === null
              ? "—"
              : `${report.summary.average_latency_ms.toLocaleString()} ms`
          }
          note="Client-observed mean"
        />
        <ReportStat
          icon={<Target size={14} />}
          label="Challenge count"
          value={report.summary.challenge_count.toLocaleString()}
          note="Submitted to this run"
        />
      </div>

      <div className="dashboard-grid">
        <Panel title="Domain accuracy" subtitle="Untested domains remain N/A">
          <div className="panel-body">
            <DomainBarChart data={domainScores} />
          </div>
        </Panel>
        <Panel
          title="Capability radar"
          subtitle="Presentation of domain accuracy"
        >
          <div className="panel-body">
            <CapabilityRadar data={domainScores} />
          </div>
        </Panel>
      </div>
      <div className="dashboard-grid">
        <Panel
          title="Difficulty performance"
          subtitle="Accuracy by challenge complexity"
        >
          <div className="panel-body">
            <DifficultyChart data={difficultyScores} />
          </div>
        </Panel>
        <Panel
          title="Latency distribution"
          subtitle="Successful request latency buckets"
        >
          <div className="panel-body">
            {report.latency_distribution.length ? (
              <LatencyChart data={report.latency_distribution} />
            ) : (
              <EmptyState
                compact
                title="Latency data unavailable"
                detail="The API did not return latency buckets."
              />
            )}
          </div>
        </Panel>
      </div>
      <Panel
        title="Domain × difficulty"
        subtitle="Empty combinations display N/A, not zero"
      >
        <div className="panel-body data-table-wrap">
          <table className="heatmap">
            <thead>
              <tr>
                <th>Domain</th>
                {allDifficulties.map((difficulty) => (
                  <th key={difficulty}>{difficulty}</th>
                ))}
              </tr>
            </thead>
            <tbody>
              {allDomains.map((domain) => (
                <tr key={domain}>
                  <td>{domainNames[domain]}</td>
                  {allDifficulties.map((difficulty) => {
                    const value =
                      report.heatmap.find(
                        (cell) =>
                          cell.domain === domain &&
                          cell.difficulty === difficulty,
                      )?.accuracy ?? null;
                    return (
                      <td key={difficulty} className={heatClass(value)}>
                        {value === null ? "N/A" : `${value}%`}
                      </td>
                    );
                  })}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Panel>

      <div style={{ marginTop: 14 }}>
        <Panel
          title="Challenge explorer"
          subtitle={`${report.results.length} individual result${report.results.length === 1 ? "" : "s"} returned by the report`}
        >
          {report.results.length ? (
            <div className="explorer-layout">
              <div className="data-table-wrap">
                <table className="data-table">
                  <thead>
                    <tr>
                      <th>Challenge ID</th>
                      <th>Domain</th>
                      <th>Level</th>
                      <th>Expected</th>
                      <th>Model response</th>
                      <th>Normalized</th>
                      <th>Result</th>
                      <th>Latency</th>
                    </tr>
                  </thead>
                  <tbody>
                    {report.results.map((result) => (
                      <tr
                        key={result.challenge_id}
                        className="clickable"
                        onClick={() => setSelectedId(result.challenge_id)}
                        aria-selected={
                          selected?.challenge_id === result.challenge_id
                        }
                      >
                        <td>
                          <button
                            className="button subtle mono"
                            onClick={() => setSelectedId(result.challenge_id)}
                          >
                            {result.challenge_id}
                          </button>
                        </td>
                        <td>{domainNames[result.domain]}</td>
                        <td>{result.difficulty}</td>
                        <td>{result.expected_answer}</td>
                        <td title={result.model_response}>
                          {result.model_response}
                        </td>
                        <td>{result.normalized_answer ?? "—"}</td>
                        <td>
                          <ResultBadge result={result} />
                        </td>
                        <td>
                          {result.latency_ms === null
                            ? "—"
                            : `${result.latency_ms} ms`}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
              {selected ? <ChallengeDetail result={selected} /> : null}
            </div>
          ) : (
            <EmptyState
              title="No challenge results yet"
              detail={
                report.status === "queued" || report.status === "running"
                  ? "The backend has not returned scored challenges. Progress will appear when status updates are available."
                  : "This evaluation report contains no evaluated challenges."
              }
            />
          )}
        </Panel>
      </div>
    </>
  );
}

function percent(value: number | null) {
  return value === null ? "N/A" : `${value.toFixed(1)}%`;
}
function heatClass(value: number | null) {
  return value === null
    ? "na"
    : value < 60
      ? "low"
      : value < 80
        ? "mid"
        : "high";
}

function ReportStat({
  icon,
  label,
  value,
  note,
}: {
  icon: React.ReactNode;
  label: string;
  value: string;
  note: string;
}) {
  return (
    <div className="stat">
      <div className="stat-label">
        {icon}
        {label}
      </div>
      <div className="stat-value">{value}</div>
      <div className="stat-note">{note}</div>
    </div>
  );
}

function ChallengeDetail({ result }: { result: ChallengeResult }) {
  return (
    <aside className="panel" aria-label={`Details for ${result.challenge_id}`}>
      <div className="panel-header">
        <div>
          <h2>{result.challenge_id}</h2>
          <p>
            {domainNames[result.domain]} · {result.difficulty}
          </p>
        </div>
        <ResultBadge result={result} />
      </div>
      <div className="panel-body stack">
        <Image
          className="detail-image"
          src={result.image_preview}
          alt={`Original ${domainNames[result.domain]} challenge image`}
          width={1024}
          height={1024}
          sizes="(max-width: 760px) 100vw, 36vw"
          unoptimized
        />
        {result.status === "infrastructure_failure" ? (
          <div className="warning-callout">
            Infrastructure failure. This challenge is excluded from accuracy
            denominators.
          </div>
        ) : result.status === "model_answer_failure" ||
          result.correct === false ? (
          <div className="warning-callout">
            Model answer failure. This response is scored incorrect; it is not
            an infrastructure failure.
          </div>
        ) : null}
        <div className="detail-cell">
          <label>Question</label>
          <p>{result.question}</p>
        </div>
        <div className="detail-grid">
          <div className="detail-cell">
            <label>Expected answer</label>
            <p>{result.expected_answer}</p>
          </div>
          <div className="detail-cell">
            <label>Normalized</label>
            <p>{result.normalized_answer ?? "Unparseable / unavailable"}</p>
          </div>
          <div className="detail-cell">
            <label>Latency</label>
            <p>
              {result.latency_ms === null
                ? "N/A"
                : `${result.latency_ms.toLocaleString()} ms`}
            </p>
          </div>
          <div className="detail-cell">
            <label>Evaluation status</label>
            <p>{result.status.replaceAll("_", " ")}</p>
          </div>
        </div>
        {result.failure_reason ? (
          <div className="warning-callout">{result.failure_reason}</div>
        ) : null}
        <div className="detail-cell">
          <label>Raw model response</label>
          <pre className="response-block">
            {result.model_response || "No response received"}
          </pre>
        </div>
        <div className="detail-cell">
          <label>Inference metadata</label>
          <pre className="response-block">
            {JSON.stringify(result.inference_metadata, null, 2)}
          </pre>
        </div>
      </div>
    </aside>
  );
}

function ResultBadge({ result }: { result: ChallengeResult }) {
  if (result.status === "infrastructure_failure") {
    return <span className="status-badge failed">Infrastructure failure</span>;
  }
  return result.correct ? (
    <span className="status-badge correct">Correct</span>
  ) : (
    <span className="status-badge incorrect">Incorrect</span>
  );
}
