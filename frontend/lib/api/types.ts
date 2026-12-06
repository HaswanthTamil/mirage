export type ChallengeDomain =
  | "chart_reasoning"
  | "ocr"
  | "object_recognition"
  | "spatial_reasoning"
  | "pattern_recognition";

export type Difficulty = "easy" | "medium" | "hard";
export type AnswerType = "string" | "integer" | "boolean";
export type EvaluationStatus =
  | "queued"
  | "running"
  | "completed"
  | "partial"
  | "failed";

export interface ChallengeDraft {
  domain: ChallengeDomain;
  difficulty: Difficulty;
  question: string;
  answer: string | number | boolean;
  answer_type: AnswerType;
  visual_data: Record<string, unknown>;
}

export interface ChallengeImage {
  data: string;
  format: "png";
  width: 1024;
  height: 1024;
  color_mode: "RGB";
  dpi: 96;
  preview_url?: string;
}

export interface StandardizedChallenge extends ChallengeDraft {
  image: ChallengeImage;
}

export interface ModelInfo {
  name: string;
  display_name?: string;
  parameter_size?: string;
  family?: string;
  recommended_timeout_seconds?: number;
  digest?: string;
  vision_capable: boolean;
  installed?: boolean;
  ollama_name?: string;
  source: "catalog" | "live" | "mock";
}

export interface BackendHealth {
  status: "connected" | "disconnected" | "checking";
  detail: string;
  mock: boolean;
}

export interface EvaluationRun {
  id: string;
  batch_id?: string;
  model: string;
  model_digest?: string;
  challenge_count: number;
  accuracy: number | null;
  status: EvaluationStatus;
  started_at: string;
  duration_ms: number | null;
  execution_mode: "live" | "mock";
  benchmark_fingerprint?: string;
  completed_challenges?: number;
  remaining_challenges?: number;
  correct?: number;
  incorrect?: number;
  execution_failures?: number;
}

export interface OverviewMetrics {
  total_challenges: number;
  total_runs: number;
  models_evaluated: number;
  average_score: number | null;
  recent_runs: EvaluationRun[];
  domain_scores: MetricPoint[];
  difficulty_scores: MetricPoint[];
  recent_activity: ActivityItem[];
}

export interface MetricPoint {
  label: string;
  value: number | null;
}

export interface ActivityItem {
  id: string;
  label: string;
  detail: string;
  occurred_at: string;
}

export interface ChallengeResult {
  challenge_id: string;
  domain: ChallengeDomain;
  difficulty: Difficulty;
  question: string;
  expected_answer: string | number | boolean;
  model_response: string;
  normalized_answer: string | null;
  correct: boolean | null;
  latency_ms: number | null;
  status: "evaluated" | "model_answer_failure" | "infrastructure_failure";
  failure_reason?: string;
  image_preview: string;
  inference_metadata: Record<string, string | number>;
}

export interface EvaluationReport {
  run_id: string;
  model: string;
  model_digest: string;
  status: EvaluationStatus;
  is_demo: boolean;
  summary: {
    macro_accuracy: number | null;
    micro_accuracy: number | null;
    evaluated: number;
    correct: number;
    incorrect: number;
    infrastructure_failures: number;
    average_latency_ms: number | null;
    challenge_count: number;
    domains_covered: number;
  };
  domain_scores: Array<MetricPoint & { correct: number; total: number }>;
  difficulty_scores: Array<MetricPoint & { correct: number; total: number }>;
  heatmap: Array<{
    domain: ChallengeDomain;
    difficulty: Difficulty;
    accuracy: number | null;
  }>;
  latency_distribution: Array<{ range: string; count: number }>;
  results: ChallengeResult[];
}

export interface ComparisonRun {
  id: string;
  model: string;
  digest: string;
  macro_accuracy: number;
  micro_accuracy: number;
  average_latency_ms: number;
  benchmark_fingerprint: string;
  settings_fingerprint: string;
  domain_scores: Record<ChallengeDomain, number | null>;
  difficulty_scores: Record<Difficulty, number | null>;
}

export interface ChallengeDisagreement {
  challenge_id: string;
  domain: ChallengeDomain;
  model_a_answer: string;
  model_b_answer: string;
  expected_answer: string;
  model_a_correct: boolean;
  model_b_correct: boolean;
}

export interface ComparisonData {
  runs: ComparisonRun[];
  disagreements: ChallengeDisagreement[];
  is_demo: boolean;
}

export interface EvaluationRequest {
  models: string[];
  model?: string;
  settings: {
    temperature: number;
    timeout_seconds: number;
    concurrency: 1;
  };
  challenges?: StandardizedChallenge[];
  challenge_count?: number;
}

export interface EvaluationBatch {
  id: string;
  batch_id: string;
  status: EvaluationStatus;
  challenge_count: number;
  challenges_source: "user" | "generated";
  created_at: string;
  runs: EvaluationRun[];
}

export interface BatchReport {
  batch: EvaluationBatch;
  reports: EvaluationReport[];
}
