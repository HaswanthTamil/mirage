import type {
  ChallengeDomain,
  ChallengeDisagreement,
  ComparisonRun,
  ComparisonData,
  Difficulty,
  EvaluationReport,
  ModelInfo,
  OverviewMetrics,
} from "./types";

export const mockModels: ModelInfo[] = [
  {
    name: "qwen3-vl:2b",
    display_name: "Qwen3-VL 2B",
    parameter_size: "2B",
    digest: "mock:qwen3-vl-2b",
    vision_capable: true,
    installed: true,
    source: "mock",
  },
  {
    name: "moondream:1.8b",
    display_name: "Moondream 1.8B",
    parameter_size: "1.8B",
    digest: "mock:moondream-1.8b",
    vision_capable: true,
    installed: true,
    source: "mock",
  },
  {
    name: "granite3.2-vision:2b",
    display_name: "Granite 3.2 Vision 2B",
    parameter_size: "2B",
    digest: "mock:granite-vision-2b",
    vision_capable: true,
    installed: true,
    source: "mock",
  },
];

export const emptyOverview: OverviewMetrics = {
  total_challenges: 0,
  total_runs: 0,
  models_evaluated: 0,
  average_score: null,
  recent_runs: [],
  domain_scores: [
    { label: "Chart reasoning", value: null },
    { label: "OCR", value: null },
    { label: "Object recognition", value: null },
    { label: "Spatial reasoning", value: null },
    { label: "Pattern recognition", value: null },
  ],
  difficulty_scores: [
    { label: "Easy", value: null },
    { label: "Medium", value: null },
    { label: "Hard", value: null },
  ],
  recent_activity: [],
};

const domains: ChallengeDomain[] = [
  "chart_reasoning",
  "ocr",
  "object_recognition",
  "spatial_reasoning",
  "pattern_recognition",
];
const difficulties: Difficulty[] = ["easy", "medium", "hard"];

const demoImage = (title: string, label: string) =>
  `data:image/svg+xml,${encodeURIComponent(`<svg xmlns="http://www.w3.org/2000/svg" width="1024" height="1024" viewBox="0 0 1024 1024"><rect width="1024" height="1024" fill="#f5f4ef"/><path d="M90 790H930M170 730V330M360 730V470M550 730V260M740 730V390" stroke="#c06445" stroke-width="76"/><path d="M90 790H930M170 790V220" fill="none" stroke="#24302e" stroke-width="8"/><text x="110" y="130" font-family="sans-serif" font-size="42" fill="#24302e">${title}</text><text x="110" y="900" font-family="sans-serif" font-size="30" fill="#59635f">${label}</text></svg>`)}`;

export const sampleReport: EvaluationReport = {
  run_id: "example-run-01",
  model: "llava:latest",
  model_digest: "illustrative digest · not a local model result",
  status: "completed",
  is_demo: true,
  summary: {
    macro_accuracy: 76,
    micro_accuracy: 76,
    evaluated: 100,
    correct: 76,
    incorrect: 24,
    infrastructure_failures: 0,
    average_latency_ms: 2340,
    challenge_count: 100,
    domains_covered: 5,
  },
  domain_scores: [
    { label: "Chart reasoning", value: 90, correct: 18, total: 20 },
    { label: "OCR", value: 75, correct: 15, total: 20 },
    { label: "Object recognition", value: 85, correct: 17, total: 20 },
    { label: "Spatial reasoning", value: 60, correct: 12, total: 20 },
    { label: "Pattern recognition", value: 70, correct: 14, total: 20 },
  ],
  difficulty_scores: [
    { label: "Easy", value: 95, correct: 38, total: 40 },
    { label: "Medium", value: 75, correct: 30, total: 40 },
    { label: "Hard", value: 40, correct: 8, total: 20 },
  ],
  heatmap: domains.flatMap((domain, domainIndex) =>
    difficulties.map((difficulty, difficultyIndex) => ({
      domain,
      difficulty,
      accuracy: [92, 82, 62, 98, 72, 42, 94, 84, 72, 90, 60, 30, 96, 70, 50][
        domainIndex * 3 + difficultyIndex
      ],
    })),
  ),
  latency_distribution: [
    { range: "< 1s", count: 8 },
    { range: "1–2s", count: 27 },
    { range: "2–3s", count: 34 },
    { range: "3–4s", count: 19 },
    { range: "4s+", count: 12 },
  ],
  results: [
    {
      challenge_id: "CH-001",
      domain: "chart_reasoning",
      difficulty: "medium",
      question: "Which category has the highest value?",
      expected_answer: "C",
      model_response: "Category C has the highest value at 84.",
      normalized_answer: "c",
      correct: true,
      latency_ms: 1890,
      status: "evaluated",
      image_preview: demoImage("Quarterly values", "A · B · C · D"),
      inference_metadata: {
        prompt_tokens: 48,
        generated_tokens: 9,
        total_duration_ms: 1890000000,
      },
    },
    {
      challenge_id: "CH-014",
      domain: "ocr",
      difficulty: "hard",
      question: "Read the code printed in the image.",
      expected_answer: "M7Q-284",
      model_response: "M7Q-234",
      normalized_answer: "m7q-234",
      correct: false,
      latency_ms: 2410,
      status: "model_answer_failure",
      image_preview: demoImage("Label transcription", "M7Q-284"),
      inference_metadata: {
        prompt_tokens: 42,
        generated_tokens: 5,
        total_duration_ms: 2410000000,
      },
    },
    {
      challenge_id: "CH-039",
      domain: "spatial_reasoning",
      difficulty: "hard",
      question: "Which shape is inside the outlined rectangle?",
      expected_answer: "Triangle",
      model_response: "The circle is inside the rectangle.",
      normalized_answer: "circle",
      correct: false,
      latency_ms: 3270,
      status: "model_answer_failure",
      image_preview: demoImage("Spatial scene", "Triangle within rectangle"),
      inference_metadata: {
        prompt_tokens: 54,
        generated_tokens: 10,
        total_duration_ms: 3270000000,
      },
    },
    {
      challenge_id: "CH-052",
      domain: "pattern_recognition",
      difficulty: "medium",
      question: "Which symbol completes the sequence?",
      expected_answer: "Square",
      model_response: "Square",
      normalized_answer: "square",
      correct: true,
      latency_ms: 1630,
      status: "evaluated",
      image_preview: demoImage("Sequence", "Circle · Square · Circle · ?"),
      inference_metadata: {
        prompt_tokens: 41,
        generated_tokens: 2,
        total_duration_ms: 1630000000,
      },
    },
    {
      challenge_id: "CH-077",
      domain: "object_recognition",
      difficulty: "easy",
      question: "How many red circles are visible?",
      expected_answer: "3",
      model_response: "I can see either two or three red circles.",
      normalized_answer: null,
      correct: false,
      latency_ms: 2760,
      status: "model_answer_failure",
      image_preview: demoImage("Shape inventory", "3 red circles"),
      inference_metadata: {
        prompt_tokens: 47,
        generated_tokens: 11,
        total_duration_ms: 2760000000,
      },
    },
  ],
};

const demoDomains: Record<ChallengeDomain, number | null> = {
  chart_reasoning: 90,
  ocr: 75,
  object_recognition: 85,
  spatial_reasoning: 60,
  pattern_recognition: 70,
};

export const sampleComparison: ComparisonRun[] = [
  {
    id: "example-run-01",
    model: "llava:latest",
    digest: "illustrative digest A",
    macro_accuracy: 76,
    micro_accuracy: 76,
    average_latency_ms: 2340,
    benchmark_fingerprint: "example-benchmark-v1",
    settings_fingerprint: "temperature=0;timeout=120",
    domain_scores: demoDomains,
    difficulty_scores: { easy: 95, medium: 75, hard: 40 },
  },
  {
    id: "example-run-02",
    model: "qwen2.5vl:7b",
    digest: "illustrative digest B",
    macro_accuracy: 81.2,
    micro_accuracy: 82,
    average_latency_ms: 3120,
    benchmark_fingerprint: "example-benchmark-v1",
    settings_fingerprint: "temperature=0;timeout=120",
    domain_scores: {
      ...demoDomains,
      ocr: 88,
      spatial_reasoning: 70,
    },
    difficulty_scores: { easy: 98, medium: 84, hard: 58 },
  },
];

export const sampleDisagreements: ChallengeDisagreement[] = [
  {
    challenge_id: "CH-014",
    domain: "ocr",
    model_a_answer: "M7Q-234",
    model_b_answer: "M7Q-284",
    expected_answer: "M7Q-284",
    model_a_correct: false,
    model_b_correct: true,
  },
  {
    challenge_id: "CH-039",
    domain: "spatial_reasoning",
    model_a_answer: "Circle",
    model_b_answer: "Triangle",
    expected_answer: "Triangle",
    model_a_correct: false,
    model_b_correct: true,
  },
  {
    challenge_id: "CH-061",
    domain: "chart_reasoning",
    model_a_answer: "Category B",
    model_b_answer: "Category D",
    expected_answer: "Category D",
    model_a_correct: false,
    model_b_correct: true,
  },
];

export const sampleComparisonData: ComparisonData = {
  runs: sampleComparison,
  disagreements: sampleDisagreements,
  is_demo: true,
};
