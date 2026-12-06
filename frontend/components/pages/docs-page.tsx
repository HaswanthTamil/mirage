import Link from "next/link";
import { ArrowUpRight, Database, Network, ShieldCheck } from "lucide-react";
import { PageHeading, Panel } from "@/components/ui/primitives";
import { API_BASE_URL, USE_MOCK_API } from "@/lib/api/client";

const endpoints = [
  ["GET", "/health", "Check API and Ollama connectivity."],
  ["GET", "/models", "List installed models and image capability."],
  ["POST", "/evaluations", "Queue a sequential evaluation run."],
  ["GET", "/evaluations/{id}", "Read status and progress."],
  [
    "GET",
    "/evaluations/{id}/report",
    "Retrieve aggregate metrics and individual results.",
  ],
  [
    "GET",
    "/evaluations/{id}/report.json",
    "Download a run report as a JSON attachment.",
  ],
  [
    "GET",
    "/evaluations/{id}/report.md",
    "Download a run report as a Markdown attachment.",
  ],
  [
    "GET",
    "/evaluations/batches/{id}/report",
    "Retrieve every model report in a multi-model batch.",
  ],
  [
    "GET",
    "/evaluations/batches/{id}/report.json",
    "Download all model reports as a JSON attachment.",
  ],
  [
    "GET",
    "/evaluations/batches/{id}/report.md",
    "Download all model reports as a Markdown attachment.",
  ],
  ["GET", "/evaluations/{id}/results", "Page through challenge-level results."],
  ["POST", "/evaluations/{id}/retry", "Retry failed inference requests only."],
  [
    "GET",
    "/evaluations/compare",
    "Compare completed runs and benchmark fingerprints.",
  ],
];

export function DocsPage() {
  return (
    <>
      <PageHeading
        eyebrow="Reference / Integration"
        title="Documentation"
        description="Frontend integration notes for the two-engine VisBench workflow."
      />
      <div className="doc-grid">
        <div className="stack">
          <Panel
            title="API surface"
            subtitle="Expected FastAPI routes · versioned under /api/v1"
          >
            <div className="panel-body">
              {endpoints.map(([method, path, detail]) => (
                <div className="endpoint-row" key={`${method}-${path}`}>
                  <span className="method">{method}</span>
                  <span className="endpoint-path">{path}</span>
                  <span className="endpoint-desc">{detail}</span>
                </div>
              ))}
            </div>
          </Panel>
          <Panel
            title="Challenge contract"
            subtitle="Engine 1 authors; Engine 2 consumes"
          >
            <div className="panel-body stack">
              <p className="page-description">
                A generated challenge includes a normalized 1024 × 1024 PNG,
                domain and difficulty, user-authored question, typed expected
                answer, and validated domain-specific visual data.
              </p>
              <pre className="response-block">{`{
  "domain": "chart_reasoning",
  "difficulty": "medium",
  "question": "Which category is highest?",
  "answer": "D",
  "answer_type": "string",
  "image": { "format": "png", "width": 1024 }
}`}</pre>
              <div className="callout">
                <strong>Scoring is deterministic.</strong> Model responses are
                normalized by declared answer type; infrastructure failures are
                excluded from accuracy, while ambiguous answers count as
                incorrect.
              </div>
            </div>
          </Panel>
        </div>
        <div className="stack">
          <Panel
            title="Runtime configuration"
            subtitle="Set in frontend/.env.local"
          >
            <div className="panel-body stack">
              <div className="detail-cell">
                <label>API base URL</label>
                <p className="mono">{API_BASE_URL}</p>
              </div>
              <div className="detail-cell">
                <label>Adapter mode</label>
                <p>
                  {USE_MOCK_API ? "Mock adapter enabled" : "Live API adapter"}
                </p>
              </div>
              <pre className="response-block">{`NEXT_PUBLIC_API_BASE_URL=http://localhost:8000/api/v1
NEXT_PUBLIC_USE_MOCK_API=true`}</pre>
              <p className="field-help">
                Live mode reads health and run state from FastAPI. Ollama
                connectivity is never assumed by the interface.
              </p>
            </div>
          </Panel>
          <Panel title="System boundary" subtitle="Two independent engines">
            <div className="panel-body stack">
              <div className="field-row">
                <Network size={15} />
                <span>
                  <strong>Challenge generator</strong>
                  <br />
                  <span className="field-help">
                    Deterministic procedural rendering. No AI involvement.
                  </span>
                </span>
              </div>
              <div className="field-row">
                <Database size={15} />
                <span>
                  <strong>Evaluation engine</strong>
                  <br />
                  <span className="field-help">
                    Ollama inference, response normalization, SQLite
                    persistence.
                  </span>
                </span>
              </div>
              <div className="field-row">
                <ShieldCheck size={15} />
                <span>
                  <strong>Local-first boundary</strong>
                  <br />
                  <span className="field-help">
                    No external AI APIs or LLM-as-a-judge scoring.
                  </span>
                </span>
              </div>
            </div>
          </Panel>
          <div className="callout">
            <strong>Benchmark limitation.</strong> Scores describe performance
            on the supplied synthetic challenge set, not universal visual
            understanding.
          </div>
        </div>
      </div>
      <div style={{ marginTop: 12 }}>
        <Link className="button" href="/challenges">
          Open Challenge Studio <ArrowUpRight size={13} />
        </Link>
      </div>
    </>
  );
}
