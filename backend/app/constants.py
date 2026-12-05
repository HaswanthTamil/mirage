"""Shared constants for the evaluation engine."""

DOMAINS = (
    "chart_reasoning",
    "ocr",
    "object_recognition",
    "spatial_reasoning",
    "pattern_recognition",
)

DIFFICULTIES = ("easy", "medium", "hard")

ANSWER_TYPES = ("string", "integer", "boolean")
ANSWER_TYPE_ALIASES = {
    "int": "integer",
    "integer": "integer",
    "string": "string",
    "boolean": "boolean",
    "bool": "boolean",
}

DOMAIN_LABELS = {
    "chart_reasoning": "Chart reasoning",
    "ocr": "OCR",
    "object_recognition": "Object recognition",
    "spatial_reasoning": "Spatial reasoning",
    "pattern_recognition": "Pattern recognition",
}

DIFFICULTY_LABELS = {
    "easy": "Easy",
    "medium": "Medium",
    "hard": "Hard",
}

# One prompt template for every model and every challenge. It deliberately
# contains no answer hints and no domain-specific wording.
PROMPT_TEMPLATE = """You are being evaluated on visual understanding.

Study the provided image and answer the following question:

{question}

Return only the answer. Do not provide explanations."""

PROMPT_VERSION = "v1"
