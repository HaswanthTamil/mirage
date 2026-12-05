"use client";

import Link from "next/link";
import { useMemo, useState } from "react";
import { useRouter } from "next/navigation";
import { ArrowUpRight, FileJson, Play, Upload } from "lucide-react";
import {
  EmptyState,
  ErrorState,
  LoadingState,
  PageHeading,
  Panel,
  StatusBadge,
} from "@/components/ui/primitives";
import { useEvaluations, useModels, useStartEvaluation } from "@/hooks/use-api";
import type { EvaluationRequest, StandardizedChallenge } from "@/lib/api/types";
import { sampleReport } from "@/lib/api/mock-data";
import { USE_MOCK_API } from "@/lib/api/client";

const validDomains = new Set([
  "chart_reasoning",
  "ocr",
  "object_recognition",
  "spatial_reasoning",
  "pattern_recognition",
]);
const validDifficulties = new Set(["easy", "medium", "hard"]);

const isChallenge = (value: unknown): value is StandardizedChallenge => {
  if (!value || typeof value !== "object") return false;
  const challenge = value as Partial<StandardizedChallenge>;
  const image = challenge.image;
  if (
    !image ||
    typeof image.data !== "string" ||
    !/^[A-Za-z0-9+/]+={0,2}$/.test(image.data) ||
    image.format !== "png" ||
    image.width !== 1024 ||
    image.height !== 1024 ||
    image.color_mode !== "RGB" ||
    image.dpi !== 96 ||
    typeof challenge.question !== "string" ||
    !challenge.question.trim() ||
    !validDomains.has(challenge.domain ?? "") ||
    !validDifficulties.has(challenge.difficulty ?? "") ||
    !challenge.visual_data ||
    typeof challenge.visual_data !== "object" ||
    challenge.answer === undefined
  )
    return false;
  if (challenge.answer_type === "string")
    return typeof challenge.answer === "string";
  if (challenge.answer_type === "integer")
    return (
      typeof challenge.answer === "number" && Number.isInteger(challenge.answer)
    );
  if (challenge.answer_type === "boolean")
    return typeof challenge.answer === "boolean";
  return false;
};

export function EvaluationsPage() {
  const router = useRouter();
  const modelQuery = useModels();
  const runQuery = useEvaluations();
  const start = useStartEvaluation();
  const [challenges, setChallenges] = useState<StandardizedChallenge[]>([]);
  const [model, setModel] = useState("");
  const [fileName, setFileName] = useState("");
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");

  const models = useMemo(
    () => modelQuery.data?.filter((item) => item.vision_capable) ?? [],
    [modelQuery.data],
  );
  const selectedModel = model || models[0]?.name || "";

  async function importFile(file?: File) {
    setError("");
    setMessage("");
    if (!file) return;
    if (file.size > 20 * 1024 * 1024) {
      setError("JSON import is limited to 20 MB.");
      return;
    }
    try {
      const parsed: unknown = JSON.parse(await file.text());
      const candidates = Array.isArray(parsed)
        ? parsed
        : parsed && typeof parsed === "object" && "challenges" in parsed
          ? (parsed as { challenges?: unknown }).challenges
          : [parsed];
      if (!Array.isArray(candidates) || candidates.length === 0)
        throw new Error("The file must contain a non-empty challenge array.");
      const valid = candidates.filter(isChallenge);
      if (valid.length !== candidates.length)
        throw new Error(
          `${candidates.length - valid.length} challenge(s) are missing required image or answer fields.`,
        );
      setChallenges(valid);
      setFileName(file.name);
      setMessage(
        `${valid.length} standardized challenge${valid.length === 1 ? "" : "s"} loaded.`,
      );
    } catch (reason) {
      setChallenges([]);
      setFileName("");
      setError(
        reason instanceof Error
          ? reason.message
          : "Could not parse challenge JSON.",
      );
    }
  }

  function startRun() {
    setError("");
    if (!selectedModel) {
      setError("Select an installed vision-capable model.");
      return;
    }
    if (!challenges.length) {
      setError("Import a standardized challenge set first.");
      return;
    }
    const request: EvaluationRequest = {
      model: selectedModel,
      settings: { temperature: 0, timeout_seconds: 120, concurrency: 1 },
      challenges,
    };
    start.mutate(request, {
      onSuccess: (run) => router.push(`/evaluations/${run.id}`),
    });
  }

  return (
    <>
      <PageHeading
        eyebrow="Engine 02 / Runs"
        title="Evaluations"
        description="Submit a standardized challenge set to a local vision-capable Ollama model and inspect run state."
      />
      <div className="mock-note" style={{ marginBottom: 14 }}>
        <FileJson size={14} />
        <span>
          {USE_MOCK_API
            ? "Mock adapter is active. Model names are examples only; starting a run creates a queued placeholder and does not execute inference."
            : "Live API mode. Status and progress are read from the evaluation backend."}
        </span>
      </div>

      <div className="split-layout">
        <div className="stack">
          <Panel
            title="Start evaluation"
            subtitle="Runs are sequential by default to limit local resource contention"
          >
            <div className="panel-body stack">
              <div className="field-grid">
                <div className="field">
                  <label htmlFor="model-select">Vision model</label>
                  <select
                    id="model-select"
                    className="select"
                    value={selectedModel}
                    onChange={(event) => setModel(event.target.value)}
                    disabled={modelQuery.isLoading || !models.length}
                  >
                    {!models.length ? (
                      <option value="">
                        {modelQuery.isLoading
                          ? "Loading models…"
                          : "No models available"}
                      </option>
                    ) : null}
                    {models.map((item) => (
                      <option key={item.name} value={item.name}>
                        {item.name}
                        {item.source === "mock" ? " · example" : ""}
                      </option>
                    ))}
                  </select>
                  {modelQuery.isError ? (
                    <span className="field-help">
                      Model discovery failed: {modelQuery.error.message}
                    </span>
                  ) : null}
                </div>
                <div className="field">
                  <label>Inference settings</label>
                  <div className="meta-line">
                    <span className="meta-chip">Temperature 0</span>
                    <span className="meta-chip">Timeout 120s</span>
                    <span className="meta-chip">Sequential</span>
                  </div>
                </div>
              </div>
              <div className="field">
                <label htmlFor="challenge-json">Challenge-set JSON</label>
                <label className="upload-zone" htmlFor="challenge-json">
                  <Upload size={18} />
                  <strong>{fileName || "Choose a JSON challenge set"}</strong>
                  <span className="field-help">
                    Accepts one standardized challenge, an array, or an object
                    with a challenges array.
                  </span>
                  <input
                    id="challenge-json"
                    type="file"
                    accept=".json,application/json"
                    onChange={(event) =>
                      void importFile(event.target.files?.[0])
                    }
                  />
                </label>
              </div>
              {message ? (
                <div className="callout" role="status">
                  <strong>{challenges.length} challenges ready.</strong>{" "}
                  {message}
                </div>
              ) : null}
              {error ? <ErrorState message={error} /> : null}
              {start.isError ? (
                <ErrorState message={start.error.message} />
              ) : null}
              <div className="form-actions">
                <button
                  className="button primary"
                  onClick={startRun}
                  disabled={
                    start.isPending || !models.length || !challenges.length
                  }
                >
                  <Play size={14} />
                  {start.isPending ? "Submitting…" : "Start Evaluation"}
                </button>
                <Link className="button" href="/challenges">
                  Create challenges <ArrowUpRight size={13} />
                </Link>
              </div>
            </div>
          </Panel>
          {start.data ? (
            <Panel
              title="Latest submission"
              subtitle="Run was accepted; current status comes from the API"
            >
              <div className="panel-body stack">
                <div className="meta-line">
                  <span className="meta-chip">{start.data.id}</span>
                  <StatusBadge status={start.data.status} />
                  <span className="meta-chip">{start.data.execution_mode}</span>
                </div>
                {start.data.completed_challenges === undefined ? (
                  <p className="field-help">
                    Progress details are not available from this adapter. No
                    live progress is being simulated.
                  </p>
                ) : (
                  <ProgressSummary run={start.data} />
                )}
              </div>
            </Panel>
          ) : null}
        </div>

        <Panel
          title="Run lifecycle"
          subtitle="Status values reported by the backend"
        >
          <div className="panel-body stack">
            <StatusRow
              status="queued"
              detail="Accepted and waiting for a worker."
            />
            <StatusRow
              status="running"
              detail="Inference requests are in progress."
            />
            <StatusRow
              status="completed"
              detail="Every valid challenge was evaluated."
            />
            <StatusRow
              status="partial"
              detail="Some challenges failed validation or execution."
            />
            <StatusRow status="failed" detail="The run could not complete." />
            <div className="callout">
              <strong>Coverage matters.</strong> Infrastructure failures are
              kept separate from incorrect model answers and excluded from
              accuracy denominators.
            </div>
          </div>
        </Panel>
      </div>

      <div style={{ marginTop: 14 }}>
        <Panel
          title="Evaluation runs"
          subtitle="Persisted executions and current backend state"
          action={
            <Link
              className="button subtle"
              href={`/evaluations/${sampleReport.run_id}`}
            >
              Example report <ArrowUpRight size={13} />
            </Link>
          }
        >
          {runQuery.isLoading ? (
            <LoadingState label="Loading evaluation runs" />
          ) : null}
          {runQuery.isError ? (
            <ErrorState message={runQuery.error.message} />
          ) : null}
          {runQuery.data?.length ? (
            <div className="data-table-wrap">
              <table className="data-table">
                <thead>
                  <tr>
                    <th>Run ID</th>
                    <th>Model</th>
                    <th>Challenges</th>
                    <th>Accuracy</th>
                    <th>Status</th>
                    <th>Started</th>
                    <th>Duration</th>
                    <th />
                  </tr>
                </thead>
                <tbody>
                  {runQuery.data.map((run) => (
                    <tr key={run.id}>
                      <td className="mono">{run.id}</td>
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
                      <td>{new Date(run.started_at).toLocaleString()}</td>
                      <td>
                        {run.duration_ms === null
                          ? "—"
                          : `${(run.duration_ms / 1000).toFixed(1)}s`}
                      </td>
                      <td>
                        <Link
                          className="icon-button"
                          href={`/evaluations/${run.id}`}
                          title="Open report"
                          aria-label={`Open ${run.id} report`}
                        >
                          <ArrowUpRight size={14} />
                        </Link>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          ) : !runQuery.isLoading && !runQuery.isError ? (
            <EmptyState
              title="No runs recorded"
              detail="Import a challenge set above and start an evaluation. The example report is illustrative only."
            />
          ) : null}
        </Panel>
      </div>
    </>
  );
}

function StatusRow({
  status,
  detail,
}: {
  status: "queued" | "running" | "completed" | "partial" | "failed";
  detail: string;
}) {
  return (
    <div className="field-row" style={{ justifyContent: "space-between" }}>
      <StatusBadge status={status} />
      <span className="field-help">{detail}</span>
    </div>
  );
}

function ProgressSummary({
  run,
}: {
  run: {
    completed_challenges?: number;
    challenge_count: number;
    remaining_challenges?: number;
    correct?: number;
    incorrect?: number;
    execution_failures?: number;
  };
}) {
  return (
    <div className="stack">
      <div className="progress-track">
        <div
          className="progress-value"
          style={{
            width: `${Math.min(100, ((run.completed_challenges ?? 0) / Math.max(1, run.challenge_count)) * 100)}%`,
          }}
        />
      </div>
      <span className="field-help">
        {run.completed_challenges ?? 0} / {run.challenge_count} ·{" "}
        {run.remaining_challenges ?? "—"} remaining · {run.correct ?? 0} correct
        · {run.incorrect ?? 0} incorrect · {run.execution_failures ?? 0}{" "}
        execution failures
      </span>
    </div>
  );
}
