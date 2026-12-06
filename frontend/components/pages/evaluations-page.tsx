"use client";

import Link from "next/link";
import { useMemo, useState } from "react";
import { useRouter } from "next/navigation";
import {
  ArrowUpRight,
  Boxes,
  FileJson,
  Play,
  Upload,
} from "lucide-react";
import {
  EmptyState,
  ErrorState,
  LoadingState,
  PageHeading,
  Panel,
  StatusBadge,
} from "@/components/ui/primitives";
import { useEvaluations, useModels, useStartEvaluation } from "@/hooks/use-api";
import type {
  EvaluationRequest,
  ModelInfo,
  StandardizedChallenge,
} from "@/lib/api/types";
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

function defaultModels(models: ModelInfo[]): string[] {
  return models.filter((item) => item.installed !== false).map((item) => item.name);
}

export function EvaluationsPage() {
  const router = useRouter();
  const modelQuery = useModels();
  const runQuery = useEvaluations();
  const start = useStartEvaluation();
  const [challenges, setChallenges] = useState<StandardizedChallenge[]>([]);
  const [selected, setSelected] = useState<string[] | null>(null);
  const [challengeCount, setChallengeCount] = useState(10);
  const [fileName, setFileName] = useState("");
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");

  const models = useMemo(
    () => modelQuery.data?.filter((item) => item.vision_capable) ?? [],
    [modelQuery.data],
  );
  const selectedModels = selected ?? defaultModels(models);
  const onlyInstalled = selectedModels.filter((name) => {
    const model = models.find((item) => item.name === name);
    return model ? model.installed !== false : false;
  });
  const timeoutSeconds = Math.max(
    120,
    ...selectedModels.map(
      (name) =>
        models.find((item) => item.name === name)
          ?.recommended_timeout_seconds ?? 120,
    ),
  );
  const slowModel = selectedModels
    .map((name) => models.find((item) => item.name === name))
    .find((item) => (item?.recommended_timeout_seconds ?? 120) > 120);

  function toggleModel(name: string) {
    setError("");
    setSelected((current) => {
      const active = current ?? defaultModels(models);
      return active.includes(name)
        ? active.filter((item) => item !== name)
        : [...active, name];
    });
  }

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

  function clearImport() {
    setChallenges([]);
    setFileName("");
    setMessage("");
  }

  function startRun() {
    setError("");
    if (!selectedModels.length) {
      setError("Select at least one vision model.");
      return;
    }
    if (onlyInstalled.length !== selectedModels.length) {
      setError(
        "One or more selected models are not installed in Ollama. Pull them first or deselect them.",
      );
      return;
    }
    const request: EvaluationRequest = {
      models: selectedModels,
      settings: { temperature: 0, timeout_seconds: timeoutSeconds, concurrency: 1 },
      ...(challenges.length
        ? { challenges }
        : { challenge_count: challengeCount }),
    };
    start.mutate(request, {
      onSuccess: (batch) => router.push(`/evaluations/batches/${batch.id}`),
    });
  }

  return (
    <>
      <PageHeading
        eyebrow="Engine 02 / Runs"
        title="Evaluations"
        description="Choose one or more local vision models, add optional test cases, and run a deterministic benchmark."
      />
      <div className="mock-note" style={{ marginBottom: 14 }}>
        <FileJson size={14} />
        <span>
          {USE_MOCK_API
            ? "Mock adapter is active. Starting a run creates a queued placeholder batch and does not execute inference."
            : "Live API mode. Models are limited to the demo catalog and run against your local Ollama instance."}
        </span>
      </div>

      <div className="split-layout">
        <div className="stack">
          <Panel
            title="Start evaluation"
            subtitle="Models run sequentially to limit local resource contention"
          >
            <div className="panel-body stack">
              <div className="field">
                <label>Vision models</label>
                <div className="model-picker">
                  {models.length ? (
                    models.map((item) => {
                      const active = selectedModels.includes(item.name);
                      const unavailable = item.installed === false;
                      return (
                        <label
                          key={item.name}
                          className={`model-option${active ? " selected" : ""}${
                            unavailable ? " unavailable" : ""
                          }`}
                        >
                          <input
                            type="checkbox"
                            checked={active}
                            onChange={() => toggleModel(item.name)}
                          />
                          <span className="model-option-copy">
                            <strong>
                              {item.display_name ?? item.name}
                              {item.parameter_size ? (
                                <span className="meta-chip">
                                  {item.parameter_size}
                                </span>
                              ) : null}
                            </strong>
                            <span className="field-help mono">{item.name}</span>
                          </span>
                          <span
                            className={`status-badge ${
                              unavailable ? "disconnected" : "connected"
                            }`}
                          >
                            {unavailable
                              ? "not installed"
                              : item.source === "mock"
                                ? "example"
                                : "installed"}
                          </span>
                        </label>
                      );
                    })
                  ) : (
                    <span className="field-help">
                      {modelQuery.isLoading
                        ? "Loading the demo model catalog…"
                        : "No vision models are available."}
                    </span>
                  )}
                </div>
                {modelQuery.isError ? (
                  <span className="field-help">
                    Model discovery failed: {modelQuery.error.message}
                  </span>
                ) : null}
                <span className="field-help">
                  {USE_MOCK_API
                    ? "Mock mode treats every catalog model as available."
                    : "Only installed Ollama tags can run. The backend resolves the exact tag."}
                </span>
              </div>

              <div className="field-grid">
                <div className="field">
                  <label>Inference settings</label>
                  <div className="meta-line">
                    <span className="meta-chip">Temperature 0</span>
                    <span className="meta-chip">Timeout {timeoutSeconds}s</span>
                    <span className="meta-chip">Sequential</span>
                  </div>
                  {slowModel ? (
                    <span className="field-help">
                      {slowModel.display_name ?? slowModel.name} is CPU-heavy;
                      each challenge is allowed up to {timeoutSeconds}s.
                    </span>
                  ) : null}
                </div>
                <div className="field">
                  <label htmlFor="challenge-count">
                    Generated challenges
                  </label>
                  <input
                    id="challenge-count"
                    className="input"
                    type="number"
                    min={1}
                    max={500}
                    value={challengeCount}
                    disabled={challenges.length > 0}
                    onChange={(event) =>
                      setChallengeCount(
                        Math.max(
                          1,
                          Math.min(500, Number(event.target.value) || 1),
                        ),
                      )
                    }
                  />
                  <span className="field-help">
                    Used only when no test-case JSON is imported. Challenges are
                    rendered on demand from the SQLite seed store.
                  </span>
                </div>
              </div>

              <div className="field">
                <label htmlFor="challenge-json">Test cases (optional)</label>
                <label className="upload-zone" htmlFor="challenge-json">
                  <Upload size={18} />
                  <strong>{fileName || "Choose a JSON challenge set"}</strong>
                  <span className="field-help">
                    Accepts one standardized challenge, an array, or an object
                    with a challenges array. Leave empty to use generated
                    challenges.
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
                {challenges.length ? (
                  <button className="button subtle" onClick={clearImport}>
                    Remove imported test cases
                  </button>
                ) : null}
              </div>

              {message ? (
                <div className="callout" role="status">
                  <strong>{challenges.length} challenges ready.</strong>{" "}
                  {message}
                </div>
              ) : null}
              {!challenges.length ? (
                <div className="callout">
                  <strong>No test cases imported.</strong> The backend will
                  render {challengeCount} challenge
                  {challengeCount === 1 ? "" : "s"} from stored generator
                  drafts when the run starts.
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
                    start.isPending ||
                    !selectedModels.length ||
                    onlyInstalled.length !== selectedModels.length
                  }
                >
                  <Play size={14} />
                  {start.isPending
                    ? "Submitting…"
                    : `Run ${selectedModels.length || 0} ${
                        selectedModels.length === 1 ? "model" : "models"
                      }`}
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
              subtitle="Batch accepted; open it for combined results"
            >
              <div className="panel-body stack">
                <div className="meta-line">
                  <span className="meta-chip">{start.data.id}</span>
                  <StatusBadge status={start.data.status} />
                  <span className="meta-chip">
                    {start.data.runs.length} model
                    {start.data.runs.length === 1 ? "" : "s"}
                  </span>
                  <span className="meta-chip">
                    {start.data.challenges_source}
                  </span>
                </div>
                <Link
                  className="button subtle"
                  href={`/evaluations/batches/${start.data.id}`}
                >
                  <Boxes size={13} /> Open batch results
                </Link>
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
                        <div className="meta-line">
                          {run.batch_id ? (
                            <Link
                              className="icon-button"
                              href={`/evaluations/batches/${run.batch_id}`}
                              title="Open combined batch results"
                              aria-label={`Open ${run.batch_id} batch results`}
                            >
                              <Boxes size={14} />
                            </Link>
                          ) : null}
                          <Link
                            className="icon-button"
                            href={`/evaluations/${run.id}`}
                            title="Open report"
                            aria-label={`Open ${run.id} report`}
                          >
                            <ArrowUpRight size={14} />
                          </Link>
                        </div>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          ) : !runQuery.isLoading && !runQuery.isError ? (
            <EmptyState
              title="No runs recorded"
              detail="Select models above and start an evaluation. The example report is illustrative only."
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
