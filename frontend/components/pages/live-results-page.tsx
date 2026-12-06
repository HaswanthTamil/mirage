"use client";

import Link from "next/link";
import { useMemo, useState } from "react";
import {
  ArrowUpRight,
  CheckCircle2,
  Clock3,
  Database,
  RefreshCw,
  Radio,
  XCircle,
} from "lucide-react";
import { EvaluationReportView } from "@/components/pages/evaluation-report-page";
import {
  EmptyState,
  ErrorState,
  LoadingState,
  PageHeading,
  Panel,
  StatusBadge,
} from "@/components/ui/primitives";
import { useEvaluations, useReport } from "@/hooks/use-api";

/**
 * Hackathon shortcut: watch the most recent run straight from SQLite instead of
 * waiting for the whole batch to finish.
 */
export function LiveResultsPage() {
  const runsQuery = useEvaluations();
  const runs = useMemo(() => runsQuery.data ?? [], [runsQuery.data]);
  const [selectedRunId, setSelectedRunId] = useState("");

  const activeRun =
    runs.find((run) => run.id === selectedRunId) ??
    runs.find((run) => run.status === "running" || run.status === "queued") ??
    runs[0];
  const reportQuery = useReport(activeRun?.id ?? "", Boolean(activeRun));
  const report = reportQuery.data;

  const completed = activeRun?.completed_challenges ?? 0;
  const total = activeRun?.challenge_count ?? 0;
  const progress = total > 0 ? Math.min(100, Math.round((completed / total) * 100)) : 0;
  const live = activeRun?.status === "queued" || activeRun?.status === "running";
  const stored = report?.results.length ?? 0;
  const lastUpdated = reportQuery.dataUpdatedAt
    ? new Date(reportQuery.dataUpdatedAt).toLocaleTimeString()
    : "—";

  function refresh() {
    void runsQuery.refetch();
    void reportQuery.refetch();
  }

  return (
    <>
      <PageHeading
        eyebrow="Engine 02 / Live results"
        title="Last run results"
        description="Challenge-by-challenge results persisted to SQLite. This tab refreshes automatically while a run is in progress, so you can see each stored test without waiting for the whole batch."
        actions={
          <button
            className="button subtle"
            onClick={refresh}
            disabled={runsQuery.isFetching || reportQuery.isFetching}
          >
            <RefreshCw
              size={14}
              className={
                runsQuery.isFetching || reportQuery.isFetching ? "spin" : ""
              }
            />
            Refresh now
          </button>
        }
      />

      {runsQuery.isLoading ? <LoadingState label="Finding the last run" /> : null}
      {runsQuery.isError ? (
        <ErrorState message={runsQuery.error.message} />
      ) : null}

      {!runsQuery.isLoading && !runsQuery.isError && !activeRun ? (
        <EmptyState
          title="No runs stored yet"
          detail="Start an evaluation and the first completed challenge will appear here automatically."
        />
      ) : null}

      {activeRun ? (
        <>
          <Panel
            title="Run progress"
            subtitle="Counts are read from the evaluation tables on every refresh"
            action={
              <div className="meta-line">
                {live ? (
                  <span className="status-badge running">
                    <Radio size={11} /> live
                  </span>
                ) : null}
                <Link
                  className="button subtle"
                  href={`/evaluations/${activeRun.id}`}
                >
                  Full report <ArrowUpRight size={13} />
                </Link>
              </div>
            }
          >
            <div className="panel-body stack">
              <div className="field-row" style={{ justifyContent: "space-between", flexWrap: "wrap", gap: 8 }}>
                <div className="meta-line">
                  <span className="meta-chip mono">{activeRun.id}</span>
                  <span className="meta-chip">{activeRun.model}</span>
                  <StatusBadge status={activeRun.status} />
                </div>
                {runs.length > 1 ? (
                  <label className="field" style={{ minWidth: 220 }}>
                    <span className="field-help">Showing run</span>
                    <select
                      className="input"
                      value={activeRun.id}
                      onChange={(event) => setSelectedRunId(event.target.value)}
                    >
                      {runs.slice(0, 20).map((run) => (
                        <option key={run.id} value={run.id}>
                          {run.id} · {run.model}
                        </option>
                      ))}
                    </select>
                  </label>
                ) : null}
              </div>

              <div>
                <div className="progress-track">
                  <div className="progress-value" style={{ width: `${progress}%` }} />
                </div>
                <div className="meta-line" style={{ marginTop: 8 }}>
                  <span className="meta-chip">
                    {completed}/{total} challenges completed
                  </span>
                  <span className="meta-chip">
                    <Database size={11} /> {stored} stored result
                    {stored === 1 ? "" : "s"}
                  </span>
                  <span className="meta-chip">
                    <CheckCircle2 size={11} /> {activeRun.correct ?? 0} correct
                  </span>
                  <span className="meta-chip">
                    <XCircle size={11} /> {activeRun.incorrect ?? 0} incorrect
                  </span>
                  <span className="meta-chip">
                    {activeRun.execution_failures ?? 0} execution failures
                  </span>
                  <span className="meta-chip">
                    <Clock3 size={11} /> updated {lastUpdated}
                  </span>
                </div>
              </div>

              <div className="callout">
                {live ? (
                  <>
                    <strong>Live.</strong> Auto-refreshing every 2 seconds. Each
                    challenge appears here as soon as its answer is scored and
                    written to SQLite.
                  </>
                ) : (
                  <>
                    <strong>Final stored results.</strong> This run is no longer
                    active; the table below shows everything persisted in the
                    database.
                  </>
                )}
              </div>
            </div>
          </Panel>

          <div style={{ marginTop: 14 }}>
            {reportQuery.isLoading ? (
              <LoadingState label="Loading stored results" />
            ) : null}
            {reportQuery.isError ? (
              <ErrorState message={reportQuery.error.message} />
            ) : null}
            {report ? (
              <EvaluationReportView report={report} embedded />
            ) : null}
          </div>
        </>
      ) : null}
    </>
  );
}
