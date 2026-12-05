"""Deterministic procedural challenge renderer.

This is a small, dependency-free (apart from Pillow) implementation of the
generator input contract described in ``docs/visual_challenge_generator_prd.md``.
It renders one canonical 1024x1024 RGB PNG per challenge and never calls an AI
service. The evaluation engine uses it to materialize SQLite-backed challenge
seeds on demand.
"""

from __future__ import annotations

import base64
import io
import json
import math
import re
from typing import Any, Callable

from PIL import Image, ImageDraw, ImageFont

from ..constants import (
    ANSWER_TYPE_ALIASES,
    ANSWER_TYPES,
    DIFFICULTIES,
    DOMAINS,
)

WIDTH = 1024
HEIGHT = 1024
DPI = 96
BACKGROUND = (250, 249, 246)
PANEL = (240, 238, 230)
INK = (30, 33, 38)
MUTED = (90, 96, 106)
GRID = (210, 207, 198)
PALETTE = (
    (200, 90, 70),
    (82, 124, 116),
    (210, 168, 77),
    (113, 132, 157),
    (90, 160, 110),
    (156, 110, 158),
)
_WHITESPACE_RE = re.compile(r"\s+")


class GeneratorError(ValueError):
    """Raised when a generator draft cannot be validated or rendered."""


def _font(size: int, *, bold: bool = False) -> ImageFont.ImageFont:
    names = (
        ("DejaVuSans-Bold.ttf", "DejaVuSans.ttf")
        if bold
        else ("DejaVuSans.ttf", "DejaVuSans-Bold.ttf")
    )
    for name in (*names, "Arial.ttf"):
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            continue
    try:
        return ImageFont.load_default(size=size)
    except TypeError:  # Older Pillow versions ignore the size argument.
        return ImageFont.load_default()


def _number(value: Any, default: float) -> float:
    try:
        parsed = float(value)
    except (TypeError, ValueError):
        return default
    return parsed if math.isfinite(parsed) else default


def _split(value: Any) -> list[str]:
    if isinstance(value, (list, tuple)):
        return [str(item).strip() for item in value if str(item).strip()]
    return [item.strip() for item in str(value or "").split(",") if item.strip()]


def _canvas() -> tuple[Image.Image, ImageDraw.ImageDraw]:
    image = Image.new("RGB", (WIDTH, HEIGHT), BACKGROUND)
    return image, ImageDraw.Draw(image)


def _text(
    draw: ImageDraw.ImageDraw,
    xy: tuple[float, float],
    text: str,
    size: int,
    fill: tuple[int, int, int] = INK,
    *,
    bold: bool = False,
    anchor: str | None = None,
) -> None:
    draw.text(xy, text, font=_font(size, bold=bold), fill=fill, anchor=anchor)


def _center_text(
    draw: ImageDraw.ImageDraw,
    y: int,
    text: str,
    size: int,
    fill: tuple[int, int, int] = INK,
    *,
    bold: bool = False,
) -> None:
    font = _font(size, bold=bold)
    left, top, right, bottom = draw.textbbox((0, 0), text, font=font)
    draw.text(
        ((WIDTH - (right - left)) / 2 - left, y - top),
        text,
        font=font,
        fill=fill,
    )


def _rotate_points(
    points: list[tuple[float, float]], cx: float, cy: float, angle: float
) -> list[tuple[float, float]]:
    if not angle:
        return points
    radians = math.radians(angle)
    cos_a, sin_a = math.cos(radians), math.sin(radians)
    return [
        (
            cx + (x - cx) * cos_a - (y - cy) * sin_a,
            cy + (x - cx) * sin_a + (y - cy) * cos_a,
        )
        for x, y in points
    ]


def _draw_shape(
    draw: ImageDraw.ImageDraw,
    shape: str,
    cx: float,
    cy: float,
    size: float,
    fill: tuple[int, int, int],
    angle: float = 0,
) -> None:
    name = shape.lower()
    half = size / 2
    if "circle" in name or "ellipse" in name:
        draw.ellipse([cx - half, cy - half, cx + half, cy + half], fill=fill)
        return
    if "triangle" in name:
        points = [(cx, cy - half), (cx - half, cy + half), (cx + half, cy + half)]
        draw.polygon(_rotate_points(points, cx, cy, angle), fill=fill)
        return
    if "rectangle" in name or "rect" in name:
        width, height = size, size * 0.65
    else:
        width = height = size
    points = [
        (cx - width / 2, cy - height / 2),
        (cx + width / 2, cy - height / 2),
        (cx + width / 2, cy + height / 2),
        (cx - width / 2, cy + height / 2),
    ]
    draw.polygon(_rotate_points(points, cx, cy, angle), fill=fill)


def _series(visual: dict[str, Any]) -> list[tuple[str, float]]:
    data = visual.get("data")
    if isinstance(data, dict) and data:
        items = [(str(key), _number(value, 0.0)) for key, value in data.items()]
    elif isinstance(data, (list, tuple)) and data:
        items = [
            (str(index + 1), _number(value, 0.0))
            for index, value in enumerate(data)
        ]
    else:
        categories = _split(
            visual.get("categories")
            or visual.get("labels")
            or visual.get("x_values")
            or "A, B, C, D"
        )
        values = visual.get("values")
        if isinstance(values, (int, float)):
            values = [values]
        raw_values = _split(values if values is not None else "28, 52, 39, 76")
        items = [
            (category, _number(raw_values[index] if index < len(raw_values) else 0, 0.0))
            for index, category in enumerate(categories)
        ]
    return items[:8]


def _render_chart(visual: dict[str, Any]) -> Image.Image:
    image, draw = _canvas()
    title = str(visual.get("title") or "Chart")
    chart_type = str(visual.get("chart_type") or "bar").strip().lower()
    x_label = str(visual.get("x_label") or "Category")
    y_label = str(visual.get("y_label") or "Value")
    series = _series(visual)

    _text(draw, (110, 62), title, 46, INK, bold=True)
    _text(draw, (110, 122), "CHART REASONING", 20, MUTED)

    if chart_type == "pie":
        total = max(1.0, sum(max(0.0, value) for _, value in series))
        box = (170, 250, 690, 770)
        angle = -90.0
        for index, (label, value) in enumerate(series):
            extent = (max(0.0, value) / total) * 360.0
            draw.pieslice(
                box,
                start=angle,
                end=angle + extent,
                fill=PALETTE[index % len(PALETTE)],
                outline=BACKGROUND,
                width=3,
            )
            angle += extent
            legend_y = 300 + index * 62
            draw.rectangle(
                [760, legend_y - 14, 788, legend_y + 14],
                fill=PALETTE[index % len(PALETTE)],
            )
            _text(draw, (804, legend_y - 18), label, 24, INK)
            _text(draw, (804, legend_y + 10), f"{value:g}", 20, MUTED)
        draw.ellipse([400, 480, 460, 540], fill=BACKGROUND)
        _center_text(draw, 860, x_label, 20, MUTED)
        return image

    left, top, right, bottom = 150, 280, 910, 760
    draw.line([(left, top), (left, bottom)], fill=INK, width=4)
    draw.line([(left, bottom), (right, bottom)], fill=INK, width=4)
    highest = max([value for _, value in series] + [1.0])
    slot = (right - left) / max(1, len(series))
    bar_width = slot * 0.55
    points: list[tuple[float, float]] = []

    for index, (label, value) in enumerate(series):
        height = (max(0.0, value) / highest) * (bottom - top - 40)
        cx = left + slot * index + slot / 2
        points.append((cx, bottom - height))
        color = PALETTE[index % len(PALETTE)]
        if chart_type in ("line", "scatter"):
            draw.ellipse(
                [cx - 11, bottom - height - 11, cx + 11, bottom - height + 11],
                fill=color,
            )
        else:
            draw.rectangle(
                [cx - bar_width / 2, bottom - height, cx + bar_width / 2, bottom],
                fill=color,
            )
            if value >= 0:
                _text(
                    draw,
                    (cx, bottom - height - 34),
                    f"{value:g}",
                    22,
                    MUTED,
                    anchor="ma",
                )
        if label:
            _text(draw, (cx, bottom + 18), label, 22, INK, anchor="ma")

    if chart_type == "line" and len(points) > 1:
        draw.line(points, fill=PALETTE[1], width=8, joint="curve")

    _center_text(draw, 850, x_label, 20, MUTED)
    _text(draw, (70, (top + bottom) / 2), y_label, 20, MUTED, anchor="mm")
    return image


def _draw_spaced_text(
    image: Image.Image,
    text: str,
    center: tuple[float, float],
    size: int,
    spacing: float,
    angle: float,
    fill: tuple[int, int, int],
) -> None:
    font = _font(size, bold=True)
    widths = [font.getlength(character) for character in text]
    total = sum(widths) + spacing * max(0, len(text) - 1)
    padding = 60
    layer = Image.new(
        "RGBA",
        (max(1, int(total) + padding * 2), size + padding * 2),
        (0, 0, 0, 0),
    )
    layer_draw = ImageDraw.Draw(layer)
    cursor = padding
    for character, width in zip(text, widths):
        layer_draw.text((cursor, padding), character, font=font, fill=fill)
        cursor += width + spacing
    rotated = layer.rotate(-angle, expand=True, resample=Image.Resampling.BICUBIC)
    image.paste(
        rotated,
        (
            int(center[0] - rotated.width / 2),
            int(center[1] - rotated.height / 2),
        ),
        rotated,
    )


def _render_ocr(visual: dict[str, Any]) -> Image.Image:
    image, draw = _canvas()
    text = str(visual.get("text") or "REFERENCE CODE")
    font_size = int(max(22, min(84, _number(visual.get("font_size"), 56))))
    rotation = max(-35.0, min(35.0, _number(visual.get("rotation"), 0.0)))
    spacing = max(0.0, min(24.0, _number(visual.get("spacing"), 4.0)))
    noise = max(0.0, min(10.0, _number(visual.get("noise_level"), 0.0)))

    _text(draw, (110, 62), "OCR DOCUMENT", 40, INK, bold=True)
    draw.rounded_rectangle(
        [120, 250, WIDTH - 120, 730],
        radius=14,
        fill=PANEL,
        outline=(170, 166, 156),
        width=4,
    )
    draw.line([(170, 330), (WIDTH - 170, 330)], fill=GRID, width=3)
    draw.line([(170, 650), (WIDTH - 170, 650)], fill=GRID, width=3)

    for index in range(int(round(noise * 2))):
        x = 180 + (index * 83) % 650
        y = 350 + (index * 47) % 250
        draw.ellipse([x, y, x + 4 + index % 3, y + 4 + index % 3], fill=(150, 146, 136))

    lines = [line for line in re.split(r"\r?\n", text) if line.strip()] or [text]
    line_height = font_size + 34
    start_y = 490 - (len(lines) - 1) * line_height / 2
    for index, line in enumerate(lines):
        _draw_spaced_text(
            image,
            line,
            (WIDTH / 2, start_y + index * line_height),
            font_size,
            spacing,
            rotation,
            INK,
        )

    _center_text(draw, 800, "Reference document", 22, MUTED)
    return image


def _render_objects(visual: dict[str, Any]) -> Image.Image:
    image, draw = _canvas()
    objects = _split(visual.get("objects") or "circle, square, triangle")[:6]
    size = max(48.0, min(180.0, _number(visual.get("size"), 110.0)))
    angle = max(-180.0, min(180.0, _number(visual.get("rotation"), 0.0)))
    scattered = "scattered" in str(visual.get("position") or "").lower()

    _text(draw, (110, 62), "OBJECT RECOGNITION", 40, INK, bold=True)
    _text(draw, (110, 122), "Procedural shape scene", 22, MUTED)

    for index, shape in enumerate(objects):
        if scattered:
            cx = 250 + (index % 3) * 230
            cy = 390 + (index // 3) * 260
        else:
            spacing = (WIDTH - 360) / max(1, len(objects))
            cx = 180 + spacing * index + spacing / 2
            cy = 520
        _draw_shape(
            draw,
            shape,
            cx,
            cy,
            size,
            PALETTE[index % len(PALETTE)],
            angle,
        )

    _center_text(draw, 830, f"{len(objects)} objects", 22, MUTED)
    return image


def _render_spatial(visual: dict[str, Any]) -> Image.Image:
    image, draw = _canvas()
    containment = str(visual.get("containment") or "inside").lower()
    overlap = str(visual.get("overlap") or "none").lower()
    orientation = str(visual.get("orientation") or "upright").lower()
    angle = -35.0 if "left" in orientation else 35.0 if "right" in orientation else 0.0

    _text(draw, (110, 62), "SPATIAL REASONING", 40, INK, bold=True)
    _text(draw, (110, 122), "Shapes and relative position", 22, MUTED)

    rectangle = [300, 290, 720, 700]
    draw.rectangle(rectangle, outline=INK, width=8)
    if overlap == "partial":
        circle_x = 330
    elif overlap == "full":
        circle_x = 400
    else:
        circle_x = 170
    _draw_shape(draw, "circle", circle_x, 495, 130, PALETTE[0])
    triangle_x = 780 if containment == "outside" else 510
    _draw_shape(draw, "triangle", triangle_x, 500, 150, PALETTE[1], angle)

    _center_text(draw, 820, "Geometry scene", 22, MUTED)
    return image


def _parse_grid(value: Any, count: int) -> tuple[int, int]:
    text = str(value or "").replace("×", "x").replace("X", "x")
    match = re.search(r"(\d+)\s*x\s*(\d+)", text)
    if match:
        columns = max(1, min(6, int(match.group(1))))
        rows = max(1, min(6, int(match.group(2))))
        return columns, rows
    columns = count if count <= 5 else 3
    rows = max(1, math.ceil(count / max(1, columns)))
    return max(1, columns), rows


def _render_pattern(visual: dict[str, Any]) -> Image.Image:
    image, draw = _canvas()
    sequence = _split(
        visual.get("sequence") or "Circle, Square, Circle, Square, ?"
    )[:9]
    columns, rows = _parse_grid(visual.get("grid"), len(sequence))
    missing = str(visual.get("missing_element") or "").lower()
    if missing and "last" in missing and sequence and "?" not in sequence[-1]:
        sequence[-1] = "?"
    rotation = _number(str(visual.get("rotation") or "0").replace("°", ""), 0.0)

    _text(draw, (110, 62), "PATTERN RECOGNITION", 40, INK, bold=True)
    _text(draw, (110, 122), "Sequence and grid rule", 22, MUTED)

    cell_w = (WIDTH - 240) / columns
    cell_h = (HEIGHT - 360) / rows
    for index, item in enumerate(sequence):
        column = index % columns
        row = index // columns
        cx = 120 + cell_w * column + cell_w / 2
        cy = 220 + cell_h * row + cell_h / 2
        if item.strip() == "?" or "missing" in item.lower():
            _text(draw, (cx, cy), "?", 84, INK, bold=True, anchor="mm")
            continue
        name = item.lower()
        shape = (
            "triangle"
            if "triangle" in name
            else "square"
            if "square" in name
            else "circle"
        )
        _draw_shape(
            draw,
            shape,
            cx,
            cy,
            96,
            PALETTE[index % len(PALETTE)],
            rotation * index,
        )

    _center_text(draw, 860, f"{columns} x {rows} grid", 22, MUTED)
    return image


_RENDERERS: dict[str, Callable[[dict[str, Any]], Image.Image]] = {
    "chart_reasoning": _render_chart,
    "ocr": _render_ocr,
    "object_recognition": _render_objects,
    "spatial_reasoning": _render_spatial,
    "pattern_recognition": _render_pattern,
}


def _normalize(image: Image.Image) -> Image.Image:
    image = image.convert("RGB")
    if image.size != (WIDTH, HEIGHT):
        ratio = min(WIDTH / image.width, HEIGHT / image.height)
        resized = image.resize(
            (
                max(1, int(round(image.width * ratio))),
                max(1, int(round(image.height * ratio))),
            ),
            Image.Resampling.LANCZOS,
        )
        canvas = Image.new("RGB", (WIDTH, HEIGHT), (255, 255, 255))
        canvas.paste(
            resized,
            ((WIDTH - resized.width) // 2, (HEIGHT - resized.height) // 2),
        )
        image = canvas
    return image


def _validate_answer(answer: Any, answer_type: str) -> Any:
    if answer_type == "string":
        if not isinstance(answer, str) or not answer.strip():
            raise GeneratorError("answer must be a non-empty string.")
        return answer
    if answer_type == "integer":
        if isinstance(answer, bool) or not isinstance(answer, int):
            raise GeneratorError("answer must be an integer.")
        return answer
    if answer_type == "boolean":
        if not isinstance(answer, bool):
            raise GeneratorError("answer must be a boolean.")
        return answer
    raise GeneratorError("answer_type must be string, integer, or boolean.")


def normalize_draft(raw: Any) -> dict[str, Any]:
    """Validate a generator draft and return a canonical copy."""
    if not isinstance(raw, dict):
        raise GeneratorError("Challenge must be a JSON object.")

    domain = str(raw.get("domain") or "").strip()
    if domain not in DOMAINS:
        raise GeneratorError(
            f"Unsupported domain '{domain}'. Use one of: {', '.join(DOMAINS)}."
        )

    difficulty = str(raw.get("difficulty") or "").strip().lower()
    if difficulty not in DIFFICULTIES:
        raise GeneratorError(
            f"Unsupported difficulty '{raw.get('difficulty')}'. "
            "Use easy, medium, or hard."
        )

    question = _WHITESPACE_RE.sub(" ", str(raw.get("question") or "")).strip()
    if not question:
        raise GeneratorError("question must be non-empty.")
    if len(question) > 4000:
        raise GeneratorError("question exceeds the 4000 character limit.")

    answer_type = ANSWER_TYPE_ALIASES.get(
        str(raw.get("answer_type") or "").strip().lower()
    )
    if not answer_type or answer_type not in ANSWER_TYPES:
        raise GeneratorError("answer_type must be string, integer, or boolean.")
    answer = _validate_answer(raw.get("answer"), answer_type)

    visual_data = raw.get("visual_data")
    if not isinstance(visual_data, dict):
        raise GeneratorError("visual_data must be a JSON object.")

    return {
        "domain": domain,
        "difficulty": difficulty,
        "question": question,
        "answer": answer,
        "answer_type": answer_type,
        "visual_data": visual_data,
    }


def _encode(image: Image.Image) -> str:
    buffer = io.BytesIO()
    image.save(buffer, format="PNG", dpi=(DPI, DPI))
    return base64.b64encode(buffer.getvalue()).decode("ascii")


def render_draft(raw: Any) -> dict[str, Any]:
    """Render one canonical standardized challenge from a generator draft."""
    draft = normalize_draft(raw)
    try:
        image = _RENDERERS[draft["domain"]](draft["visual_data"])
    except GeneratorError:
        raise
    except Exception as exc:  # Pillow errors become a clear generator error.
        raise GeneratorError(
            f"Could not render the {draft['domain']} challenge: {exc}"
        ) from exc
    image = _normalize(image)
    return {
        **draft,
        "image": {
            "data": _encode(image),
            "format": "png",
            "width": WIDTH,
            "height": HEIGHT,
            "color_mode": "RGB",
            "dpi": DPI,
        },
    }


def materialize_challenges(raw_challenges: list[Any]) -> list[Any]:
    """Render drafts while leaving already-standardized challenges untouched."""
    materialized: list[Any] = []
    for raw in raw_challenges:
        if (
            isinstance(raw, dict)
            and isinstance(raw.get("image"), dict)
            and isinstance(raw["image"].get("data"), str)
        ):
            materialized.append(raw)
            continue
        try:
            materialized.append(render_draft(raw))
        except GeneratorError:
            # Keep the original so the evaluator can record a per-challenge
            # input failure instead of rejecting the whole run.
            materialized.append(raw)
    return materialized


def draft_fingerprint(draft: dict[str, Any]) -> str:
    canonical = json.dumps(draft, sort_keys=True, separators=(",", ":"), default=str)
    import hashlib

    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()
