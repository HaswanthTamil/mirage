# PRD: Multimodal AI Evaluation Engine

**Version:** 1.0 \| **Scope:** Hackathon MVP \| **Role:** Engine 2

## 1. Product overview

### Purpose

Build an evaluation engine that measures the visual understanding
capabilities of locally hosted multimodal AI models through Ollama.

The engine accepts standardized visual challenges, submits each image
and question to a selected Ollama vision model, collects its response,
compares it against the expected answer, and generates a detailed
report.

### Core responsibilities

1.  Discover installed Ollama models and select a vision-capable model.
2.  Execute a benchmark against the selected model.
3.  Collect model responses and execution metadata.
4.  Normalize responses using deterministic rules.
5.  Score responses against expected answers using deterministic
    comparators.
6.  Aggregate scores by domain, difficulty, and overall benchmark.
7.  Generate structured results and visual analytics.

### Design principles

-   Ollama is the only model execution backend.
-   No external AI APIs.
-   AI is used only for the model-under-test's inference.
-   No LLM-as-a-judge or AI-based scoring.
-   Scoring and aggregation are deterministic.
-   Identical normalized responses and expected answers must yield
    identical scores.
-   Model responses and failures must be inspectable.
-   Model execution and scoring must be separate components.

The model itself may be nondeterministic. The scoring process must not
be.

## 2. Scope

### In scope

-   Ollama connectivity and model discovery.
-   Vision model selection.
-   Benchmark input validation.
-   Image and question submission.
-   Sequential batch execution.
-   Response collection and normalization.
-   String, integer, and boolean scoring.
-   Domain-wise and difficulty-wise metrics.
-   Micro- and macro-average scores.
-   Latency and execution metrics.
-   Failure handling and retry.
-   Persistent evaluation results.
-   Visual reports and model comparisons.

### Out of scope

-   Cloud model APIs.
-   OpenAI, Gemini, Claude, or other provider integrations.
-   Model training or fine-tuning.
-   AI-based answer judging.
-   AI-generated explanations.
-   Automated model installation or downloading.
-   Universal claims about visual intelligence.
-   Persistent image hosting.

## 3. System architecture

``` text
             Standardized Challenges
                       |
                       v
              Benchmark Validator
                       |
                       v
             Evaluation Orchestrator
                       |
                       v
              Ollama Integration
                       |
                       v
               Model Responses
                       |
                       v
              Response Normalizer
                       |
                       v
            Deterministic Scoring
                       |
                       v
              Score Aggregation
                       |
                       v
             Report Generation
                       |
                       v
              Visual Analytics
```

### Component responsibilities

  -----------------------------------------------------------------------
  Component                           Responsibility
  ----------------------------------- -----------------------------------
  Benchmark validator                 Validate challenge objects and
                                      image data

  Evaluation orchestrator             Manage a run and its progress

  Ollama integration                  Discover models and submit
                                      image/question requests

  Response normalizer                 Convert model output into a
                                      comparable representation

  Scoring engine                      Determine correctness using typed
                                      deterministic rules

  Aggregator                          Calculate domain, difficulty, and
                                      cumulative metrics

  Repository                          Persist runs and individual results

  Report generator                    Produce structured analytics for
                                      the frontend
  -----------------------------------------------------------------------

## 4. Input specification

The engine accepts a model identifier and an array of challenge objects
from Engine 1.

### 4.1 Example request

``` json
{
  "model": "llava",
  "settings": {
    "temperature": 0,
    "timeout_seconds": 120,
    "concurrency": 1
  },
  "challenges": [
    {
      "image": {
        "data": "<base64_encoded_png>",
        "format": "png",
        "width": 1024,
        "height": 1024,
        "color_mode": "RGB",
        "dpi": 96
      },
      "question": "Which category has the highest sales?",
      "answer": "Electronics",
      "answer_type": "string",
      "difficulty": "medium",
      "domain": "chart_reasoning"
    }
  ]
}
```

### 4.2 Input validation

Validate: - Model identifier is supplied. - Challenge collection is
non-empty. - Every challenge follows the standardized schema. - Images
are valid Base64 and decodable. - Image format and dimensions are
supported. - Questions are non-empty. - Answers match their declared
types. - Domains and difficulty values are supported.

Invalid challenges should be reported individually. Do not silently omit
malformed challenges or include them in scoring denominators.

## 5. Ollama integration

### 5.1 Connectivity

Default Ollama base URL: `http://localhost:11434`

Use: - `GET /api/tags` to list installed models. - `POST /api/chat` to
submit image and question inputs.

The base URL should be configurable.

### 5.2 Model discovery and capability

The engine must: - Check Ollama connectivity. - Retrieve installed model
names and identifiers. - Allow selection of a model. - Check whether the
selected model supports image input. - Handle missing models and
unsupported vision inputs clearly.

Model installation does not imply vision capability. Maintain a
configurable capability registry or allowlist for known vision-capable
models. A failed image request should also be reported clearly.

### 5.3 Model execution

Each challenge is submitted independently using the Ollama chat API.

Example payload:

``` json
{
  "model": "llava",
  "messages": [
    {
      "role": "user",
      "content": "Study the image and answer: Which category has the highest sales? Return only the answer.",
      "images": ["<base64_encoded_image>"]
    }
  ],
  "stream": false,
  "options": {
    "temperature": 0
  }
}
```

Use a consistent prompt template for every model and challenge. Do not
include expected answers or domain-specific hints.

Suggested prompt:

``` text
You are being evaluated on visual understanding.

Study the provided image and answer the following question:

{question}

Return only the answer. Do not provide explanations.
```

### 5.4 Configuration

  Parameter           Default Purpose
  ------------- ------------- ---------------------------------
  Temperature               0 Reduce response variability
  Timeout         120 seconds Bound inference time
  Concurrency               1 Avoid local resource contention
  Streaming          Disabled Simplify response collection

Temperature zero does not guarantee identical outputs across hardware,
model versions, or inference implementations.

### 5.5 Execution strategy

Use sequential execution by default. Local vision models can compete for
RAM, VRAM, CPU, and GPU resources. Parallel requests can cause memory
failures or unpredictable latency.

Concurrency can be configurable later, but should remain bounded.

### 5.6 Collected metadata

Capture where available: - Model name and digest. - Raw model
response. - Total client-observed request latency. - Ollama total
duration. - Prompt evaluation duration. - Generation duration. - Prompt
token count. - Generated token count. - Request status and error
details.

Distinguish Ollama-reported timings from client-observed end-to-end
latency.

## 6. Response normalization

Models may return an answer embedded in a sentence.

Example: - Expected: `Electronics` - Model:
`The Electronics category has the highest sales.`

The normalizer should extract a comparable answer using deterministic,
type-specific rules.

### 6.1 String normalization

-   Trim leading and trailing whitespace.
-   Collapse repeated whitespace.
-   Compare case-insensitively.
-   Do not rewrite words, infer synonyms, or remove meaningful
    punctuation automatically.

### 6.2 Integer normalization

-   Accept a bare integer.
-   Optionally extract one clearly identifiable integer from a short
    response.
-   Reject responses with multiple plausible candidate integers.
-   Reject malformed or ambiguous numeric output.
-   Do not silently round decimals or infer which number the model
    intended.

### 6.3 Boolean normalization

Recognize explicit equivalents:

  True     False
  -------- ---------
  `true`   `false`
  `yes`    `no`

Do not infer a boolean from vague explanations or conflicting
statements.

### 6.4 Unparseable and ambiguous responses

Mark a response as `unparseable` or `ambiguous` when it is empty,
contains conflicting answers, cannot be converted to the declared type,
is malformed, or does not provide a distinguishable answer.

These are model answer failures, not infrastructure failures.

## 7. Deterministic scoring engine

The scoring engine must be pure application logic. It must not call
Ollama or any other AI service.

It receives the expected answer, answer type, and normalized model
answer. It returns correctness and a binary score.

### 7.1 Individual challenge score

-   Correct: `1`
-   Incorrect: `0`

  Expected      Model answer   Result        Score
  ------------- -------------- ----------- -------
  Electronics   Electronics    Correct           1
  42            39             Incorrect         0
  true          yes            Correct           1
  Circle        Square         Incorrect         0

### 7.2 Domain-wise accuracy

`Domain accuracy = correct evaluated answers / total evaluated answers × 100`

Infrastructure failures are not included in the denominator. Unparseable
model responses are included as incorrect evaluated answers.

### 7.3 Difficulty-wise accuracy

Calculate accuracy independently for easy, medium, and hard challenges
using the same denominator rules as domain scoring.

### 7.4 Cumulative metrics

Report two separate cumulative scores.

**Micro-average (overall accuracy)**

`Micro = total correct answers / total successfully evaluated challenges × 100`

This weights each challenge equally.

**Macro-average (domain-balanced accuracy)**

`Macro = mean of the accuracy percentages for domains that contain successfully evaluated challenges`

This gives each tested domain equal weight, regardless of the number of
questions in it.

Use domain-balanced accuracy as the headline metric and overall accuracy
as a secondary metric.

### 7.5 Coverage and N/A domains

-   A domain with no evaluated challenges must display `N/A`.
-   Macro-average includes only domains with evaluated challenges.
-   Always report the number of domains covered.
-   A run with zero successfully evaluated challenges must not receive a
    final accuracy score.

## 8. Evaluation run management

An evaluation run represents one benchmark execution against one
selected model.

### 8.1 Run metadata

  Field                Description
  -------------------- ------------------------------------------------
  Run ID               Unique run identifier
  Model                Selected Ollama model
  Model digest         Model identifier/digest where available
  Ollama version       Installed Ollama version where available
  Start time           Run start
  End time             Run completion
  Total challenges     Submitted challenge count
  Evaluated            Successfully executed and scored challenges
  Correct              Number of correct responses
  Incorrect            Number of incorrect responses
  Execution failures   Infrastructure failures
  Micro accuracy       Overall accuracy
  Macro accuracy       Domain-balanced accuracy
  Average latency      Mean successful inference latency
  Status               Queued, running, completed, partial, or failed

### 8.2 Status values

-   `queued`
-   `running`
-   `completed`
-   `partial`
-   `failed`

A run is partial if some challenges could not be executed or scored
because of infrastructure or input failures.

### 8.3 Failure classification

  Situation                Classification           Scoring treatment
  ------------------------ ------------------------ -------------------
  Wrong model answer       Incorrect                Score 0
  Ambiguous answer         Model answer failure     Score 0
  Unparseable answer       Model answer failure     Score 0
  Model refusal            Model answer failure     Score 0
  Ollama unavailable       Infrastructure failure   Exclude
  Request timeout          Infrastructure failure   Exclude
  Image decoding failure   Input failure            Exclude
  Model crash              Infrastructure failure   Exclude

Keep infrastructure failures separate from model mistakes. Report
execution coverage alongside accuracy.

### 8.4 Retry

-   Retry only failed inference requests.
-   Preserve original failure records.
-   Record every retry attempt.
-   Use the latest successful response for final scoring.
-   Do not automatically retry successful requests.

## 9. Result schemas

### 9.1 Individual challenge result

``` json
{
  "challenge_index": 1,
  "domain": "chart_reasoning",
  "difficulty": "medium",
  "question": "Which category has the highest sales?",
  "expected_answer": "Electronics",
  "model_response": "Electronics has the highest sales.",
  "normalized_answer": "electronics",
  "correct": true,
  "score": 1,
  "latency_ms": 2340,
  "status": "evaluated"
}
```

### 9.2 Evaluation report

``` json
{
  "run_id": "run_001",
  "model": "llava",
  "status": "completed",
  "summary": {
    "total_challenges": 100,
    "evaluated": 100,
    "correct": 78,
    "incorrect": 22,
    "execution_failures": 0,
    "overall_accuracy": 78.0,
    "domain_balanced_accuracy": 76.5
  },
  "domain_scores": {
    "chart_reasoning": {"correct": 18, "total": 20, "accuracy": 90.0},
    "ocr": {"correct": 15, "total": 20, "accuracy": 75.0},
    "object_recognition": {"correct": 17, "total": 20, "accuracy": 85.0},
    "spatial_reasoning": {"correct": 12, "total": 20, "accuracy": 60.0},
    "pattern_recognition": {"correct": 16, "total": 20, "accuracy": 80.0}
  },
  "difficulty_scores": {
    "easy": 95.0,
    "medium": 78.0,
    "hard": 61.0
  },
  "performance": {
    "average_latency_ms": 2340,
    "total_execution_time_ms": 234000
  },
  "results": []
}
```

Values are illustrative. The actual report must include all individual
challenge results.

## 10. Visual analytics

The frontend should present the results in a dashboard.

### 10.1 Overall performance

Show domain-balanced accuracy, overall micro accuracy, evaluated
challenge count, correct and incorrect count, execution failure count,
and benchmark coverage.

### 10.2 Domain performance

Use a horizontal bar chart for chart reasoning, OCR, object recognition,
spatial reasoning, and pattern recognition. Show N/A for domains with no
evaluated challenges.

### 10.3 Capability radar chart

Use domain accuracy values as radar axes. The radar is a presentation of
existing metrics, not an additional scoring method.

### 10.4 Difficulty performance

Show easy, medium, and hard accuracy to reveal how performance changes
with challenge complexity.

### 10.5 Domain × difficulty heatmap

  Domain       Easy   Medium   Hard
  ---------- ------ -------- ------
  Charts       100%      90%    80%
  OCR          100%      75%    50%
  Objects       95%      85%    70%
  Spatial       90%      60%    40%
  Patterns      95%      80%    65%

These are illustrative values. Empty combinations must display N/A, not
zero.

### 10.6 Failed challenge explorer

Allow users to inspect the original image, question, expected answer,
full model response, normalized response, correctness, error
classification, and latency.

Aggregate scores show how much a model struggles; failed examples help
users inspect where it struggles.

### 10.7 Latency analytics

Display average, median, minimum, and maximum latency, plus per-domain
latency and cold-start/warm latency where identifiable. Do not interpret
latency as pure model efficiency without considering hardware, model
loading, and runtime conditions.

## 11. Model comparison

Allow comparison of completed evaluation runs from different Ollama
models.

Comparison is valid only when both runs use the same benchmark
challenges and equivalent evaluation settings.

Display: - Overall accuracy. - Domain-wise accuracy. - Difficulty-wise
accuracy. - Average latency. - Per-question disagreements. - Execution
coverage.

Record model names and digests. Different model versions should not be
treated as identical.

## 12. API specification

  ------------------------------------------------------------------------------------
  Method                  Endpoint                             Responsibility
  ----------------------- ------------------------------------ -----------------------
  GET                     `/api/v1/health`                     Check Ollama
                                                               connectivity

  GET                     `/api/v1/models`                     List installed models

  POST                    `/api/v1/evaluations`                Start evaluation

  GET                     `/api/v1/evaluations/{id}`           Get run status and
                                                               summary

  GET                     `/api/v1/evaluations/{id}/report`    Retrieve complete
                                                               report

  GET                     `/api/v1/evaluations/{id}/results`   Retrieve individual
                                                               results

  POST                    `/api/v1/evaluations/{id}/retry`     Retry failed challenges

  GET                     `/api/v1/evaluations/compare`        Compare completed runs
  ------------------------------------------------------------------------------------

### 12.1 Start evaluation

`POST /api/v1/evaluations`

The request contains a model identifier, inference settings, and an
array of standardized challenge objects.

Return immediately with a run ID and `queued` status. Execute the run in
a background worker so the HTTP request does not remain open for the
duration of inference.

### 12.2 Progress reporting

The run status endpoint should expose current status, total challenge
count, completed count, remaining count, correct and incorrect counts,
and infrastructure failure count.

The frontend can poll this endpoint during execution.

## 13. Persistence

Unlike Engine 1, Engine 2 should persist evaluation results. It does not
need to persist image binaries.

Use SQLite for the MVP.

Persist: - Evaluation run metadata. - Model identifier and digest. -
Inference settings. - Individual model responses. - Normalized
answers. - Correctness and scores. - Latency metadata. - Failure and
retry records. - Aggregated metrics.

Use a unique run ID to associate challenge results with their parent
run.

For fair comparison, retain a benchmark fingerprint or stable challenge
identifiers. The current challenge schema has no challenge ID, so derive
a stable fingerprint from canonical metadata and image bytes, or extend
the shared schema in a future version.

## 14. Performance and resource management

1.  Sequential inference by default.
2.  Configurable request timeout.
3.  Bounded concurrency.
4.  Release decoded image buffers after each challenge.
5.  Persist results incrementally.
6.  Expose run progress.
7.  Support graceful interruption.
8.  Avoid retaining all decoded images in memory.

Capture average, median, minimum, and maximum latency, plus per-domain
latency where useful. Distinguish cold-start model loading from warm
inference when possible.

## 15. Security and operational constraints

-   Configure the Ollama base URL explicitly.
-   Avoid exposing the Ollama port publicly.
-   Validate image payloads and enforce size limits.
-   Validate model identifiers.
-   Restrict outbound connections to the configured Ollama endpoint.
-   Avoid logging Base64 image payloads.
-   Do not expose local environment details in error messages.
-   Handle connection interruptions and model crashes gracefully.

## 16. Technology stack

  Component              Technology
  ---------------------- --------------------------------
  API                    FastAPI
  Ollama integration     Ollama REST API
  HTTP client            HTTPX
  Validation             Pydantic
  Scoring                Pure Python
  Persistence            SQLite
  Background execution   FastAPI worker/background task
  Analytics              Pandas / NumPy
  Frontend               Next.js + Tailwind CSS
  Charts                 Recharts
  Testing                Pytest

Redis, Kafka, distributed workers, and a separate analytics database are
unnecessary for the MVP.

## 17. Testing requirements

### 17.1 Scoring tests

  Test                            Expected result
  ------------------------------- -----------------
  Exact string match              Correct
  Case-insensitive string match   Correct
  Whitespace differences          Correct
  Different string                Incorrect
  Exact integer match             Correct
  Different integer               Incorrect
  Boolean true vs yes             Correct
  Boolean true vs no              Incorrect
  Ambiguous integer response      Unparseable
  Empty response                  Unparseable
  Invalid answer type             Rejected

### 17.2 Aggregation tests

-   Verify micro-average.
-   Verify macro-average.
-   Verify difficulty-wise scores.
-   Verify untested domains display N/A.
-   Verify infrastructure failures are excluded from accuracy
    denominators.
-   Verify unparseable model answers count as incorrect.
-   Verify partial runs are reported correctly.
-   Verify comparison requires matching benchmark challenges.

### 17.3 Ollama integration tests

-   Model discovery.
-   Vision model selection.
-   Image submission.
-   Response collection.
-   Timeout handling.
-   Unavailable model handling.
-   Model execution failures.
-   Timing metadata collection.

Mock Ollama responses for routine automated tests. Live model inference
should be reserved for integration tests.

## 18. Suggested project structure

``` text
evaluation-engine/
├── app/
│   ├── main.py
│   ├── api/
│   │   ├── models.py
│   │   └── evaluations.py
│   ├── core/
│   │   ├── config.py
│   │   └── exceptions.py
│   ├── integrations/
│   │   └── ollama.py
│   ├── services/
│   │   ├── orchestrator.py
│   │   ├── response_normalizer.py
│   │   ├── scoring.py
│   │   ├── aggregation.py
│   │   └── reporting.py
│   ├── schemas/
│   │   ├── challenge.py
│   │   ├── evaluation.py
│   │   └── results.py
│   ├── storage/
│   │   ├── database.py
│   │   └── repositories.py
│   └── workers/
│       └── evaluation_worker.py
├── tests/
│   ├── test_scoring.py
│   ├── test_normalizer.py
│   ├── test_aggregation.py
│   ├── test_orchestrator.py
│   └── test_ollama.py
├── requirements.txt
└── README.md
```

## 19. Acceptance criteria

### Model integration

-   [ ] Connects to a running Ollama instance.
-   [ ] Lists installed models.
-   [ ] Supports selecting a vision-capable model.
-   [ ] Submits images and questions.
-   [ ] Collects responses and execution metadata.

### Evaluation

-   [ ] Accepts multiple standardized challenges.
-   [ ] Executes challenges independently.
-   [ ] Normalizes model responses.
-   [ ] Supports string, integer, and boolean validation.
-   [ ] Calculates deterministic individual scores.
-   [ ] Calculates domain-wise and difficulty-wise scores.
-   [ ] Calculates micro- and macro-average scores.
-   [ ] Handles failures and partial runs correctly.

### Reporting

-   [ ] Generates structured reports.
-   [ ] Displays overall and domain-balanced accuracy.
-   [ ] Displays domain performance.
-   [ ] Displays difficulty performance.
-   [ ] Displays domain × difficulty heatmap.
-   [ ] Displays failed challenges.
-   [ ] Displays latency metrics.
-   [ ] Supports model comparison on identical benchmarks.

### Operations

-   [ ] No external AI APIs.
-   [ ] No LLM-based answer judging.
-   [ ] Results persist in SQLite.
-   [ ] Image binaries need not be persistently stored.
-   [ ] Evaluation does not block API requests.
-   [ ] Scoring tests run without Ollama.

## 20. Critical design decisions

### A. Standardize the prompt

Use the same prompt structure for every model and challenge. Do not
reveal expected answers or provide extra hints.

### B. Keep scoring independent

``` text
Model Response
      |
      v
Response Normalizer
      |
      v
Typed Answer Parser
      |
      v
Deterministic Comparator
      |
      v
Correct / Incorrect
      |
      v
Score Aggregator
      |
      v
Visual Report
```

### C. Record the benchmarking environment

Record Ollama version, model name and digest, hardware information where
available, inference settings, benchmark composition, and evaluation
timestamp.

### D. State benchmark limitations

The score measures performance on the supplied synthetic benchmark. It
does not establish universal visual intelligence or real-world accuracy
on arbitrary photographs, documents, or screenshots.

## 21. Final system boundary

Engine 1 authors and renders challenges. Engine 2 executes those
challenges against Ollama models and evaluates their responses.

``` text
       USER-AUTHORED CHALLENGES
                  |
                  v
       VISUAL GENERATION ENGINE
                  |
                  v
         STANDARDIZED CHALLENGES
                  |
                  v
       MULTIMODAL EVALUATION ENGINE
                  |
                  v
                OLLAMA
                  |
                  v
           MODEL RESPONSES
                  |
                  v
        DETERMINISTIC SCORING
                  |
                  v
          PERFORMANCE REPORTS
```

**Core principle:** The model under test is the only AI participant.
Everything around it---benchmark validation, response normalization,
scoring, aggregation, and reporting---is ordinary, testable application
code.
