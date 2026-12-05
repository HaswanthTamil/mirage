"use client";

import Link from "next/link";
import {
  Activity,
  ArrowRight,
  BarChart3,
  Boxes,
  CircleGauge,
  Cpu,
  Plus,
  Server,
} from "lucide-react";
import {
  DomainBarChart,
  DifficultyChart,
} from "@/components/charts/analytics-charts";
import {
  EmptyState,
  ErrorState,
  LoadingState,
  PageHeading,
  Panel,
  StatusBadge,
} from "@/components/ui/primitives";
import { useOverview } from "@/hooks/use-api";
import { sampleReport } from "@/lib/api/mock-data";
import { USE_MOCK_API } from "@/lib/api/client";

const number = new Intl.NumberFormat("en-US");

export function OverviewPage() {
  const query = useOverview();
  const metrics = query.data;

  return (
    <>
      <PageHeading
        eyebrow="Workspace / Overview"
        title="Benchmark workspace"
        description="A reproducible view of generated challenges and local vision-model evaluations."
        actions={
          <Link className="button primary" href="/challenges">
            <Plus size={14} /> New challenge
          </Link>
        }
      />
      {query.isLoading ? (
        <LoadingState label="Loading workspace metrics" />
      ) : null}
      {query.isError ? <ErrorState message={query.error.message} /> : null}
      {metrics ? (
        <>
          <div className="stat-grid">
            <Stat
              icon={<Boxes size={14} />}
              label="Challenges generated"
              value={number.format(metrics.total_challenges)}
              note="Across all saved benchmark sets"
            />
            <Stat
              icon={<Activity size={14} />}
              label="Evaluation runs"
              value={number.format(metrics.total_runs)}
              note="Persisted run history"
            />
            <Stat
              icon={<Cpu size={14} />}
              label="Models evaluated"
              value={number.format(metrics.models_evaluated)}
              note="Unique model digests"
            />
            <Stat
              icon={<CircleGauge size={14} />}
              label="Average benchmark score"
              value={
                metrics.average_score === null
                  ? "—"
                  : `${metrics.average_score.toFixed(1)}%`
              }
              note="Domain-balanced mean"
            />
          </div>

          <div className="dashboard-grid">
            <Panel
              title="Domain performance"
              subtitle="Accuracy by evaluated challenge domain"
            >
              <div className="panel-body">
                <DomainBarChart data={metrics.domain_scores} />
              </div>
            </Panel>
            <Panel
              title="Difficulty profile"
              subtitle="Accuracy by challenge complexity"
            >
              <div className="panel-body">
                <DifficultyChart data={metrics.difficulty_scores} />
              </div>
            </Panel>
          </div>

          <div className="dashboard-lower">
            <Panel
              title="Recent evaluations"
              subtitle="Latest runs across local models"
              action={
                <Link className="button subtle" href="/evaluations">
                  All runs <ArrowRight size={13} />
                </Link>
              }
            >
              {metrics.recent_runs.length ? (
                <div className="data-table-wrap">
                  <table className="data-table">
                    <thead>
                      <tr>
                        <th>Run ID</th>
                        <th>Model</th>
                        <th>Challenges</th>
                        <th>Accuracy</th>
                        <th>Status</th>
                      </tr>
                    </thead>
                    <tbody>
                      {metrics.recent_runs.slice(0, 5).map((run) => (
                        <tr key={run.id}>
                          <td>
                            <Link
                              className="mono"
                              href={`/evaluations/${run.id}`}
                            >
                              {run.id}
                            </Link>
                          </td>
                          <td>{run.model}</td>
                          <td>{run.challenge_count}</td>
                          <td>
                            {run.accuracy === null
                              ? "—"
                              : `${run.accuracy.toFixed(1)}%`}
                          </td>
                          <td>
                            <StatusBadge status={run.status} />
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              ) : (
                <EmptyState
                  title="No evaluation runs yet"
                  detail="Start a run after importing a challenge set to see model performance here."
                />
              )}
            </Panel>
            <Panel
              title="Recent activity"
              subtitle="Challenge and evaluation events"
            >
              {metrics.recent_activity.length ? (
                <div className="panel-body stack">
                  {metrics.recent_activity.slice(0, 5).map((item) => (
                    <div key={item.id}>
                      <strong>{item.label}</strong>
                      <p className="field-help">
                        {item.detail} ·{" "}
                        {new Date(item.occurred_at).toLocaleString()}
                      </p>
                    </div>
                  ))}
                </div>
              ) : (
                <EmptyState
                  title="Activity will appear here"
                  detail="Generation and evaluation events are recorded by the backend."
                />
              )}
            </Panel>
          </div>

          {USE_MOCK_API ? (
            <div className="mock-note" style={{ marginTop: 12 }}>
              <Server size={14} />
              <span>
                Mock adapter is active. The dashboard shows an empty workspace
                until the API returns real run data.{" "}
                <Link href={`/evaluations/${sampleReport.run_id}`}>
                  <u>Open the clearly labeled example report</u>
                </Link>
                .
              </span>
              <BarChart3 size={14} aria-hidden="true" />
            </div>
          ) : null}
        </>
      ) : null}
    </>
  );
}

function Stat({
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
