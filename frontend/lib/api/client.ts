import {
  emptyOverview,
  mockModels,
  sampleComparisonData,
  sampleReport,
} from "./mock-data";
import type {
  BackendHealth,
  BatchReport,
  ChallengeDraft,
  ComparisonData,
  EvaluationBatch,
  EvaluationReport,
  EvaluationRequest,
  EvaluationRun,
  ModelInfo,
  OverviewMetrics,
  StandardizedChallenge,
} from "./types";

export const API_BASE_URL =
  process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://localhost:8000/api/v1";
export const USE_MOCK_API = process.env.NEXT_PUBLIC_USE_MOCK_API !== "false";

const mockRuns: EvaluationRun[] = [];
const mockBatches = new Map<string, EvaluationBatch>();

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(`${API_BASE_URL}${path}`, {
    ...init,
    headers: { "Content-Type": "application/json", ...init?.headers },
  });
  if (!response.ok) {
    let detail = `Request failed (${response.status})`;
    try {
      const body: unknown = await response.json();
      if (
        body &&
        typeof body === "object" &&
        "detail" in body &&
        typeof body.detail === "string"
      ) {
        detail = body.detail;
      }
    } catch {
      // Keep the status-based message when the body is not JSON.
    }
    throw new Error(detail);
  }
  return response.json() as Promise<T>;
}

export const api = {
  async health(): Promise<BackendHealth> {
    if (USE_MOCK_API) {
      return {
        status: "disconnected",
        detail: "Mock adapter active · backend not contacted",
        mock: true,
      };
    }
    try {
      const result = await request<{ status?: string; connected?: boolean }>(
        "/health",
      );
      const connected = result.connected ?? result.status === "connected";
      return {
        status: connected ? "connected" : "disconnected",
        detail: connected
          ? "FastAPI and Ollama are reachable"
          : "Ollama is not reachable",
        mock: false,
      };
    } catch {
      return {
        status: "disconnected",
        detail: "Evaluation API is not reachable",
        mock: false,
      };
    }
  },

  async models(): Promise<ModelInfo[]> {
    if (USE_MOCK_API) return mockModels;
    const result = await request<{ models: ModelInfo[] }>("/models");
    return result.models;
  },

  async overview(): Promise<OverviewMetrics> {
    if (USE_MOCK_API) {
      const completedRuns = mockRuns.filter(
        (run) => run.status === "completed",
      );
      return {
        ...emptyOverview,
        total_runs: mockRuns.length,
        models_evaluated: new Set(completedRuns.map((run) => run.model)).size,
        recent_runs: [...mockRuns],
      };
    }
    return request<OverviewMetrics>("/overview");
  },

  async evaluations(): Promise<EvaluationRun[]> {
    if (USE_MOCK_API) return [...mockRuns];
    const result = await request<{ evaluations: EvaluationRun[] }>(
      "/evaluations",
    );
    return result.evaluations;
  },

  async comparison(): Promise<ComparisonData> {
    if (USE_MOCK_API) return sampleComparisonData;
    return request<ComparisonData>("/evaluations/compare");
  },

  async startEvaluation(input: EvaluationRequest): Promise<EvaluationBatch> {
    if (!USE_MOCK_API) {
      return request<EvaluationBatch>("/evaluations", {
        method: "POST",
        body: JSON.stringify(input),
      });
    }
    const batchId = `batch-mock-${Date.now().toString(36)}`;
    const challengeCount =
      input.challenges?.length ?? input.challenge_count ?? 10;
    const runs: EvaluationRun[] = input.models.map((model, index) => ({
      id: `${batchId}-${index + 1}`,
      batch_id: batchId,
      model,
      challenge_count: challengeCount,
      accuracy: null,
      status: "queued",
      started_at: new Date().toISOString(),
      duration_ms: null,
      execution_mode: "mock",
    }));
    const batch: EvaluationBatch = {
      id: batchId,
      batch_id: batchId,
      status: "queued",
      challenge_count: challengeCount,
      challenges_source: input.challenges?.length ? "user" : "generated",
      created_at: new Date().toISOString(),
      runs,
    };
    mockBatches.set(batchId, batch);
    mockRuns.unshift(...runs);
    return batch;
  },

  async batchReport(id: string): Promise<BatchReport> {
    if (!USE_MOCK_API) {
      return request<BatchReport>(
        `/evaluations/batches/${encodeURIComponent(id)}/report`,
      );
    }
    const batch = mockBatches.get(id);
    if (!batch) throw new Error("Evaluation batch not found");
    return {
      batch,
      reports: batch.runs.map((run) => mockReportForRun(run)),
    };
  },

  async report(id: string): Promise<EvaluationReport> {
    if (!USE_MOCK_API)
      return request<EvaluationReport>(
        `/evaluations/${encodeURIComponent(id)}/report`,
      );
    if (id === sampleReport.run_id) return sampleReport;
    const run = mockRuns.find((item) => item.id === id);
    if (!run) throw new Error("Evaluation report not found");
    return mockReportForRun(run);
  },

  async generateChallenge(
    draft: ChallengeDraft,
    previewSvg: string,
  ): Promise<StandardizedChallenge> {
    if (!USE_MOCK_API) {
      return request<StandardizedChallenge>("/challenges/generate", {
        method: "POST",
        body: JSON.stringify(draft),
      });
    }
    const data = await rasterizeSvg(previewSvg);
    return {
      ...draft,
      image: {
        data,
        format: "png",
        width: 1024,
        height: 1024,
        color_mode: "RGB",
        dpi: 96,
        preview_url: `data:image/svg+xml,${encodeURIComponent(previewSvg)}`,
      },
    };
  },
};

function mockReportForRun(run: EvaluationRun): EvaluationReport {
  return {
    ...sampleReport,
    run_id: run.id,
    model: run.model,
    model_digest: run.model_digest ?? "mock adapter · digest unavailable",
    status: run.status,
    is_demo: false,
    summary: {
      ...sampleReport.summary,
      challenge_count: run.challenge_count,
      evaluated: 0,
      correct: 0,
      incorrect: 0,
      infrastructure_failures: 0,
      macro_accuracy: null,
      micro_accuracy: null,
      average_latency_ms: null,
      domains_covered: 0,
    },
    domain_scores: sampleReport.domain_scores.map((score) => ({
      ...score,
      value: null,
      correct: 0,
      total: 0,
    })),
    difficulty_scores: sampleReport.difficulty_scores.map((score) => ({
      ...score,
      value: null,
      correct: 0,
      total: 0,
    })),
    heatmap: sampleReport.heatmap.map((cell) => ({
      ...cell,
      accuracy: null,
    })),
    latency_distribution: [],
    results: [],
  };
}

function rasterizeSvg(svg: string): Promise<string> {
  return new Promise((resolve, reject) => {
    const image = new Image();
    const url = URL.createObjectURL(new Blob([svg], { type: "image/svg+xml" }));
    image.onload = async () => {
      const canvas = document.createElement("canvas");
      canvas.width = 1024;
      canvas.height = 1024;
      const context = canvas.getContext("2d");
      if (!context) {
        URL.revokeObjectURL(url);
        reject(new Error("Canvas is not available in this browser"));
        return;
      }
      context.fillStyle = "#ffffff";
      context.fillRect(0, 0, canvas.width, canvas.height);
      context.drawImage(image, 0, 0, canvas.width, canvas.height);
      URL.revokeObjectURL(url);
      try {
        resolve(
          await encodeRgbPng(context.getImageData(0, 0, 1024, 1024).data),
        );
      } catch (error) {
        reject(error);
      }
    };
    image.onerror = () => {
      URL.revokeObjectURL(url);
      reject(new Error("Could not render the challenge preview"));
    };
    image.src = url;
  });
}

async function encodeRgbPng(rgba: Uint8ClampedArray): Promise<string> {
  const width = 1024;
  const height = 1024;
  const stride = width * 3 + 1;
  const scanlines = new Uint8Array(height * stride);
  for (let y = 0; y < height; y += 1) {
    const row = y * stride;
    scanlines[row] = 0;
    for (let x = 0; x < width; x += 1) {
      const source = (y * width + x) * 4;
      const target = row + 1 + x * 3;
      scanlines[target] = rgba[source];
      scanlines[target + 1] = rgba[source + 1];
      scanlines[target + 2] = rgba[source + 2];
    }
  }

  const compressed = new Uint8Array(
    await new Response(
      new Blob([scanlines])
        .stream()
        .pipeThrough(new CompressionStream("deflate")),
    ).arrayBuffer(),
  );
  const header = new Uint8Array(13);
  const headerView = new DataView(header.buffer);
  headerView.setUint32(0, width);
  headerView.setUint32(4, height);
  header[8] = 8;
  header[9] = 2;

  const physical = new Uint8Array(9);
  const physicalView = new DataView(physical.buffer);
  const pixelsPerMeter = Math.round(96 / 0.0254);
  physicalView.setUint32(0, pixelsPerMeter);
  physicalView.setUint32(4, pixelsPerMeter);
  physical[8] = 1;

  const png = concatenate(
    new Uint8Array([137, 80, 78, 71, 13, 10, 26, 10]),
    pngChunk("IHDR", header),
    pngChunk("pHYs", physical),
    pngChunk("IDAT", compressed),
    pngChunk("IEND", new Uint8Array()),
  );
  let binary = "";
  for (let offset = 0; offset < png.length; offset += 0x8000) {
    binary += String.fromCharCode(...png.subarray(offset, offset + 0x8000));
  }
  return btoa(binary);
}

function pngChunk(name: string, data: Uint8Array): Uint8Array {
  const type = new TextEncoder().encode(name);
  const chunk = new Uint8Array(12 + data.length);
  new DataView(chunk.buffer).setUint32(0, data.length);
  chunk.set(type, 4);
  chunk.set(data, 8);
  new DataView(chunk.buffer).setUint32(
    8 + data.length,
    pngCrc32(chunk.subarray(4, 8 + data.length)),
  );
  return chunk;
}

function pngCrc32(bytes: Uint8Array): number {
  let crc = 0xffffffff;
  for (const byte of bytes) {
    crc ^= byte;
    for (let bit = 0; bit < 8; bit += 1) {
      crc = (crc >>> 1) ^ (crc & 1 ? 0xedb88320 : 0);
    }
  }
  return (crc ^ 0xffffffff) >>> 0;
}

function concatenate(...parts: Uint8Array[]): Uint8Array {
  const output = new Uint8Array(
    parts.reduce((total, part) => total + part.length, 0),
  );
  let offset = 0;
  for (const part of parts) {
    output.set(part, offset);
    offset += part.length;
  }
  return output;
}
