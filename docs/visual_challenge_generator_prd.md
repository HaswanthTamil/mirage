# PRD: Visual Challenge Generation Engine

**Version:** 1.0 \| **Scope:** Hackathon MVP \| **Role:** Engine 1

## 1. Product overview

### Purpose

Build a deterministic, on-demand engine that renders user-authored
visual challenges for evaluating multimodal AI models. The user supplies
the visual data, question, expected answer, answer type, difficulty, and
domain. The engine renders and normalizes the image, validates the
request, and packages everything into a standardized challenge response.

This is a renderer and challenge packager---not an autonomous benchmark
author.

### Core responsibilities

1.  Validate the selected domain and domain-specific visual data.
2.  Render exactly one image using deterministic, non-AI code.
3.  Normalize the image to the canonical image specification.
4.  Preserve the user-provided question, answer, answer type,
    difficulty, and domain.
5.  Validate the final response schema.
6.  Return one standardized challenge.

### Design principles

-   **No AI:** No model calls, AI image generation, or LLM-based
    question generation.
-   **On-demand:** Generate images only when requested.
-   **Stateless rendering:** No persistent image storage is required.
-   **Deterministic:** Identical inputs and renderer versions should
    produce identical outputs.
-   **User-controlled:** The engine does not invent or modify questions,
    answers, or difficulty.
-   **Domain-independent output:** Every renderer returns the same
    top-level schema.
-   **Separation of concerns:** Domain renderers do not implement API or
    response-encoding logic.

## 2. Scope

### In scope

-   User-authored challenge requests.
-   Domain-specific visual data schemas.
-   Procedural image rendering.
-   Image normalization.
-   Question and answer metadata preservation.
-   Difficulty and domain validation.
-   Standardized response generation.
-   Deterministic rendering.
-   API endpoints and automated tests.

### Out of scope

-   AI-generated images.
-   Automatic question or answer generation.
-   Semantic verification of user-provided answers.
-   Model integration, evaluation, scoring, or analytics.
-   User accounts.
-   Persistent image hosting or image databases.
-   Benchmark execution.

## 3. Supported domains

Each domain has its own input schema and renderer. All renderers must
produce the same output contract.

  -----------------------------------------------------------------------
  Domain                  Example visual data     Suggested renderer
  ----------------------- ----------------------- -----------------------
  `chart_reasoning`       Chart type, title,      Matplotlib
                          axes, labels, series    
                          and values              

  `ocr`                   Text, font, size,       Pillow
                          rotation, spacing,      
                          noise and background    

  `object_recognition`    Shapes, colors,         Pillow / SVG
                          positions, dimensions   
                          and overlap             

  `spatial_reasoning`     Objects, coordinates,   Pillow / SVG
                          dimensions and          
                          relationships           

  `pattern_recognition`   Grid, sequence,         NumPy + Pillow
                          shape/color rules and   
                          missing cells           
  -----------------------------------------------------------------------

### 3.1 Chart reasoning

Support bar charts, line charts, pie charts, scatter plots, and
histograms. The user supplies all chart data and presentation
parameters. The renderer must not generate questions or calculate
expected answers.

### 3.2 OCR

Support user-provided text, font family and size, rotation, alignment,
multiple text regions, foreground/background colors, spacing, line
breaks, and optional blur, noise, distortion, or low contrast. The user
supplies the question and expected transcription.

### 3.3 Object recognition

Support procedural scenes containing circles, triangles, squares,
rectangles, polygons, colors, sizes, coordinates, rotation, repeated
objects, and partial overlap where supported. Initially, this tests
recognition of generated geometric objects---not semantic recognition of
real-world objects such as cars, animals, or people.

### 3.4 Spatial reasoning

Support scenes with objects at known coordinates and dimensions.
Renderers should allow relative positions, containment, overlap,
distance, and orientation to be represented visually.

### 3.5 Pattern recognition

Support repeating sequences, alternating shapes or colors, grid
patterns, symmetry, rotation patterns, and missing-element puzzles. The
user supplies the visual specification and expected answer.

## 4. Input specification

Every request contains common challenge metadata and domain-specific
visual data.

### 4.1 Example request

``` json
{
  "domain": "chart_reasoning",
  "difficulty": "medium",
  "visual_data": {
    "chart_type": "bar",
    "title": "Quarterly Sales",
    "x_label": "Category",
    "y_label": "Sales",
    "data": {
      "Electronics": 85,
      "Furniture": 45,
      "Clothing": 65
    }
  },
  "question": "Which category has the highest sales?",
  "answer": "Electronics",
  "answer_type": "string"
}
```

### 4.2 Common fields

  -------------------------------------------------------------------------
  Field            Type                          Required Description
  ---------------- ---------------- --------------------- -----------------
  `domain`         String enum                        Yes Supported visual
                                                          domain

  `difficulty`     String enum                        Yes `easy`, `medium`,
                                                          or `hard`

  `visual_data`    Object                             Yes Domain-specific
                                                          rendering
                                                          instructions

  `question`       String                             Yes One user-authored
                                                          question

  `answer`         String, integer,                   Yes User-provided
                   or boolean                             expected answer

  `answer_type`    String enum                        Yes `string`, `int`,
                                                          or `boolean`
  -------------------------------------------------------------------------

The actual JSON answer type must match `answer_type`. A boolean must not
be accepted as an integer merely because Python treats `bool` as a
subclass of `int`.

### 4.3 Domain-specific schemas

Each domain must have a separately defined Pydantic input model. The
`visual_data` object must be validated against the selected domain's
model before rendering. Do not accept arbitrary unvalidated rendering
instructions.

For the MVP, keep domain schemas intentionally small. Avoid exposing
every possible styling or rendering option.

## 5. Canonical image specification

Every renderer must pass its output through a shared normalization
layer.

  Property             Required value
  -------------------- --------------------
  Width                1024 pixels
  Height               1024 pixels
  Aspect ratio         1:1
  Format               PNG
  Color mode           RGB
  Bit depth            8 bits per channel
  DPI metadata         96 × 96
  Transparency         Disabled
  Default background   White (`#FFFFFF`)

### 5.1 Normalization rules

1.  Receive the image from the domain renderer.
2.  Decode it into an image representation.
3.  Preserve aspect ratio.
4.  Fit it within a 1024 × 1024 canvas.
5.  Center the content and add padding where necessary.
6.  Convert to RGB.
7.  Export as PNG with 96 × 96 DPI metadata.
8.  Verify final dimensions, format, color mode, and DPI metadata.

Normalization must not destroy intentional difficulty. For example,
small OCR text must not be enlarged until it becomes trivially readable.
DPI is metadata and does not itself determine pixel detail.

### 5.2 Clipping and layout

Renderers should use safe margins and detect content that falls outside
the canvas where feasible. The normalizer must not silently crop
important content to force a fit. If content cannot be rendered safely,
return a validation or rendering error.

## 6. Standardized output schema

Every successful generation request returns exactly this top-level
structure:

``` json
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
```

### 6.1 Field definitions

  Field                Type                         Constraint
  -------------------- ---------------------------- -----------------------------------
  `image.data`         String                       Base64-encoded PNG bytes
  `image.format`       String                       Always `png`
  `image.width`        Integer                      Always `1024`
  `image.height`       Integer                      Always `1024`
  `image.color_mode`   String                       Always `RGB`
  `image.dpi`          Integer                      Always `96`
  `question`           String                       Non-empty; preserved from request
  `answer`             String / integer / boolean   Preserved from request
  `answer_type`        Enum                         `string`, `int`, `boolean`
  `difficulty`         Enum                         `easy`, `medium`, `hard`
  `domain`             Enum                         Supported domain identifier

No domain-specific fields may be added to the top-level response. Do not
add IDs, timestamps, seeds, or renderer metadata to this contract unless
the consuming system explicitly revises the shared schema.

### 6.2 Preservation rule

The engine must preserve the user's question, answer, answer type,
difficulty, and domain. It may validate them, but it must not rewrite,
infer, or silently correct them.

## 7. Architecture

Use a plugin-style renderer architecture.

``` text
                 Generation API
                       |
                 Request Validator
                       |
                  Domain Registry
                       |
       +---------------+---------------+
       |               |               |
     Charts           OCR            Objects
   Matplotlib        Pillow         Pillow/SVG
       |               |               |
    Spatial         Patterns       ...
       |               |
       +---------------+
                       |
              Image Normalizer
                       |
               Output Validator
                       |
             Challenge Packager
                       |
             Standardized Response
```

### 7.1 Component responsibilities

  Component            Responsibility
  -------------------- --------------------------------------------
  API layer            Receive requests and return responses
  Domain registry      Resolve a domain to its renderer
  Input schemas        Validate common and domain-specific fields
  Domain renderer      Render one image from supplied visual data
  Image normalizer     Apply canonical image specifications
  Output validator     Validate image and response invariants
  Challenge packager   Combine image and user-provided metadata

### 7.2 Common renderer interface

``` python
from typing import Protocol
from PIL import Image

class Renderer(Protocol):
    def render(self, visual_data: dict) -> Image.Image:
        # Render one image from validated domain-specific data.
        ...
```

The renderer should return an image object. It should not encode Base64,
construct HTTP responses, or modify challenge metadata.

### 7.3 Domain registry

Register renderers by domain identifier. The API should not contain
domain-specific rendering branches.

Adding a domain requires: 1. A domain-specific input schema. 2. A
renderer implementing the common interface. 3. A registry entry. 4.
Tests for rendering and output validity.

## 8. API specification

### `POST /api/v1/generate`

Accepts one challenge request and returns one standardized challenge.

**Success:** `200 OK`

  Status   Meaning
  -------- -----------------------------------------------
  `400`    Invalid common request fields
  `404`    Unsupported domain
  `422`    Invalid domain data or unrenderable challenge
  `500`    Unexpected internal error

Example error:

``` json
{
  "error": {
    "code": "UNSUPPORTED_DOMAIN",
    "message": "The requested domain is not supported."
  }
}
```

### `GET /api/v1/domains`

Returns supported domain identifiers and short descriptions.

### `GET /api/v1/domains/{domain}/schema`

Returns the accepted input schema or a machine-readable schema reference
for the selected domain.

## 9. Determinism and versioning

Identical inputs and the same renderer version should produce identical
rendered image bytes wherever the underlying rendering environment
permits.

Requirements: - Do not use uncontrolled randomness. - If a renderer
needs randomness, accept an explicit seed in its domain-specific visual
data. - Use local, explicitly seeded random generators. - Pin relevant
rendering-library and font versions for reproducibility. - Treat changes
to rendering logic or dependencies that alter output as a new renderer
version.

The shared challenge response schema does not need to expose renderer
version in the MVP.

## 10. Validation responsibilities

### The engine validates

-   Domain is supported.
-   Difficulty is valid.
-   Domain-specific visual data is structurally valid.
-   Question is non-empty.
-   Answer is non-null and matches its declared type.
-   Rendering completes successfully.
-   Image is decodable and conforms to canonical specifications.
-   Output follows the universal schema.

### The engine does not validate

-   Whether the expected answer is semantically correct.
-   Whether the question is a good question.
-   Whether the image truly supports the supplied answer.
-   Whether the selected difficulty is appropriate.
-   Whether a generated image is challenging for a particular model.

These are authoring responsibilities. The frontend should provide an
image preview so the user can inspect the rendered image before using it
in a benchmark.

## 11. Performance and resource management

Initial engineering targets:

  Metric                       Target
  ---------------------------- ----------------------------------
  Image dimensions             1024 × 1024
  Persistent image storage     None
  AI API calls                 Zero
  Typical generation latency   Under 2 seconds
  Concurrent generation        Start with 2--4 bounded requests
  Image handling               In memory

These are targets to measure, not guaranteed performance.

Requirements: - Close temporary buffers after encoding. - Avoid global
caches of generated images. - Limit request payload size. - Bound
concurrent rendering. - Avoid unnecessarily large intermediate images. -
Return clear errors for rendering timeouts or memory failures. - Account
for Base64's approximately one-third size overhead over the original
binary image.

No database is required for the generator MVP.

## 12. Testing requirements

  Test                                    Expected result
  --------------------------------------- ---------------------------------
  Valid chart request                     Standardized challenge returned
  Valid OCR request                       Standardized challenge returned
  Valid object request                    Standardized challenge returned
  Valid spatial request                   Standardized challenge returned
  Valid pattern request                   Standardized challenge returned
  Unsupported domain                      Appropriate error
  Invalid difficulty                      Request rejected
  Invalid domain data                     Request rejected
  Answer type mismatch                    Request rejected
  Empty question                          Request rejected
  Corrupt renderer output                 Request rejected
  Image normalization                     Exact canonical properties
  Metadata preservation                   User fields unchanged
  Identical inputs and renderer version   Identical output image

Tests should also verify that different valid visual inputs produce
meaningful visual variation. Image hashes alone are not sufficient to
establish challenge diversity.

## 13. Recommended technology stack

  Component                      Technology
  ------------------------------ ----------------
  API                            FastAPI
  Schemas and validation         Pydantic
  Charts                         Matplotlib
  OCR scene rendering            Pillow
  Object and spatial rendering   Pillow / SVG
  Pattern generation             NumPy + Pillow
  Image normalization            Pillow
  Testing                        Pytest

## 14. Suggested project structure

``` text
visual-engine/
├── app/
│   ├── main.py
│   ├── api/
│   │   └── routes.py
│   ├── schemas/
│   │   ├── common.py
│   │   ├── charts.py
│   │   ├── ocr.py
│   │   ├── objects.py
│   │   ├── spatial.py
│   │   └── patterns.py
│   ├── renderers/
│   │   ├── base.py
│   │   ├── charts.py
│   │   ├── ocr.py
│   │   ├── objects.py
│   │   ├── spatial.py
│   │   └── patterns.py
│   ├── core/
│   │   ├── registry.py
│   │   ├── normalizer.py
│   │   └── validator.py
│   └── services/
│       └── challenge_builder.py
├── tests/
├── requirements.txt
└── README.md
```

## 15. Acceptance criteria

-   [ ] User can submit one valid challenge request.
-   [ ] All five domain renderers are supported.
-   [ ] Each domain has a validated input schema.
-   [ ] Every renderer returns the same standardized output structure.
-   [ ] User-provided question, answer, answer type, difficulty, and
    domain are preserved.
-   [ ] Every image conforms to canonical specifications.
-   [ ] No AI API calls are made.
-   [ ] No persistent image storage is required.
-   [ ] Invalid requests are rejected with useful errors.
-   [ ] Determinism is tested within renderer versions.
-   [ ] Automated tests cover every renderer and the shared
    normalization layer.
-   [ ] API documentation is available.

## 16. Non-negotiable architectural constraints

1.  One request produces exactly one challenge.
2.  One challenge contains exactly one image, one question, and one
    expected answer.
3.  The user authors the question, answer, answer type, difficulty, and
    domain.
4.  Domain-specific visual data is validated against a domain-specific
    schema.
5.  Every renderer uses the shared normalization pipeline.
6.  Every successful response follows the same output schema.
7.  No AI is used anywhere in this engine.
8.  No persistent media storage is required.
9.  The engine does not claim to verify semantic correctness of
    user-authored answers.
10. The generator remains independent of the evaluation engine.

**Core principle:** Treat each challenge as a user-authored test case.
The engine's job is to render it faithfully, normalize the image, and
package it reliably---not to decide what the challenge should ask or
what its answer should be.
