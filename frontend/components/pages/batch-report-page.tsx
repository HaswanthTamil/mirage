"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { ArrowLeft, Layers } from "lucide-react";
import { ReportActions } from "@/components/report-actions";
import {
  EmptyState,
  ErrorState,
  LoadingState,
  PageHeading,
  Panel,
  StatusBadge,
} from "@/components/ui/primitives";
import { EvaluationReportView } from "@/components/pages/evaluation-report-page";
import { useBatchReport } from "@/hooks/use-api";

export function BatchReportPage({ id }: { id: string }) {
  const query = useBatchReport(id);
  const [selectedRunId, setSelectedRunId] = useState("");
  const [printAll, setPrintAll] = useState(false);

  useEffect(() => {
    if (!printAll) return;
    const reset = () => setPrintAll(false);
    window.addEventListener("afterprint", reset);
    const timer = window.setTimeout(() => window.print(), 400);
    return () => {
      window.clearTimeout(timer);
      window.removeEventListener("afterprint", reset);
    };
  }, [printAll]);

  if (query.isLoading)
    return <LoadingState label="Loading multi-model evaluation" />;
  if (query.isError || !query.data)
    return (
      <div className="stack">
        <ErrorState message={query.error?.message ?? "Batch not found."} />
        <Link className="button" href="/evaluations">
          <ArrowLeft size={14} /> Back to evaluations
        </Link>
      </div>
    );

  const { batch, reports } = query.data;
  const selected =
    reports.find((report) => report.run_id === selectedRunId) ?? reports[0];

  return (
    <>
      <PageHeading
        eyebrow={`Batch / ${batch.id}`}
        title="Multi-model evaluation"
        description={`${batch.challenge_count} ${
          batch.challenge_count === 1 ? "challenge" : "challenges"
        } · ${
          batch.challenges_source === "generated"
            ? "rendered on demand from SQLite seeds"
            : "user-supplied test cases"
        }`}
        actions={
          <>
            <ReportActions
              batchId={batch.id}
              onPrint={() => setPrintAll(true)}
            />
            <StatusBadge status={batch.status} />
            <Link className="button" href="/evaluations">
              <ArrowLeft size={14} /> Runs
            </Link>
          </>
        }
      />

      <Panel
        title="Model comparison"
        subtitle="Select a model to inspect its full challenge-level report"
      >
        <div className="panel-body stack">
          <div className="data-table-wrap">
            <table className="data-table">
              <thead>
                <tr>
                  <th>Model</th>
                  <th>Macro</th>
                  <th>Micro</th>
                  <th>Evaluated</th>
                  <th>Failures</th>
                  <th>Avg latency</th>
                  <th>Status</th>
                  <th />
                </tr>
              </thead>
              <tbody>
                {reports.map((report) => (
                  <tr key={report.run_id}>
                    <td>{report.model}</td>
                    <td>{percent(report.summary.macro_accuracy)}</td>
                    <td>{percent(report.summary.micro_accuracy)}</td>
                    <td>{report.summary.evaluated.toLocaleString()}</td>
                    <td>
                      {report.summary.infrastructure_failures.toLocaleString()}
                    </td>
                    <td>
                      {report.summary.average_latency_ms === null
                        ? "—"
                        : `${report.summary.average_latency_ms.toLocaleString()} ms`}
                    </td>
                    <td>
                      <StatusBadge status={report.status} />
                    </td>
                    <td>
                      <button
                        className={`button ${
                          selected?.run_id === report.run_id
                            ? "primary"
                            : "subtle"
                        }`}
                        onClick={() => setSelectedRunId(report.run_id)}
                      >
                        <Layers size={13} /> Inspect
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          {reports.length > 1 ? (
            <div className="meta-line">
              {reports.map((report) => (
                <button
                  key={report.run_id}
                  className={`button ${
                    selected?.run_id === report.run_id ? "primary" : "subtle"
                  }`}
                  onClick={() => setSelectedRunId(report.run_id)}
                >
                  {report.model}
                </button>
              ))}
            </div>
          ) : null}
        </div>
      </Panel>

      <div style={{ marginTop: 14 }}>
        {reports.length === 0 ? (
          <EmptyState
            title="No model reports"
            detail="This batch does not contain any evaluation runs."
          />
        ) : printAll ? (
          reports.map((report) => (
            <section className="report-section" key={report.run_id}>
              <h2 className="report-section-title">{report.model}</h2>
              <EvaluationReportView report={report} embedded />
            </section>
          ))
        ) : selected ? (
          <EvaluationReportView report={selected} embedded />
        ) : null}
      </div>
    </>
  );
}

function percent(value: number | null) {
  return value === null ? "N/A" : `${value.toFixed(1)}%`;
}
