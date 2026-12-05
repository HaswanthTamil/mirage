"""Generate a deterministic local demo challenge set for Engine 2.

Engine 1 (challenge generation) is out of scope for this MVP, and the demo must
work without any external assets. This script renders simple, self-contained
PNG challenges covering every domain, difficulty, and answer type so the
evaluation UI can be exercised end to end.

Usage:
    python scripts/make_demo_challenges.py
    python scripts/make_demo_challenges.py --out ../data/demo_challenges.json
"""

from __future__ import annotations

import argparse
import base64
import io
import json
from pathlib import Path
from typing import Any

from PIL import Image, ImageDraw, ImageFont

WIDTH = 1024
HEIGHT = 1024
DPI = 96
BACKGROUND = (250, 249, 246)
INK = (30, 33, 38)
ACCENT = (200, 90, 70)
MUTED = (90, 96, 106)


def _font(size: int) -> ImageFont.ImageFont:
    for name in ("DejaVuSans-Bold.ttf", "DejaVuSans.ttf", "Arial.ttf"):
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            continue
    try:
        return ImageFont.load_default(size=size)
    except TypeError:  # Older Pillow
        return ImageFont.load_default()


def _image() -> tuple[Image.Image, ImageDraw.ImageDraw]:
    image = Image.new("RGB", (WIDTH, HEIGHT), BACKGROUND)
    return image, ImageDraw.Draw(image)


def _center_text(
    draw: ImageDraw.ImageDraw,
    y: int,
    text: str,
    size: int,
    fill: tuple[int, int, int] = INK,
) -> None:
    font = _font(size)
    left, top, right, bottom = draw.textbbox((0, 0), text, font=font)
    draw.text(
        ((WIDTH - (right - left)) / 2 - left, y - top),
        text,
        font=font,
        fill=fill,
    )


def _encode(image: Image.Image) -> str:
    buffer = io.BytesIO()
    image.save(buffer, format="PNG", dpi=(DPI, DPI))
    return base64.b64encode(buffer.getvalue()).decode("ascii")


def _challenge(
    image: Image.Image,
    *,
    question: str,
    answer: Any,
    answer_type: str,
    difficulty: str,
    domain: str,
    visual_data: dict[str, Any] | None = None,
) -> dict[str, Any]:
    return {
        "image": {
            "data": _encode(image),
            "format": "png",
            "width": WIDTH,
            "height": HEIGHT,
            "color_mode": "RGB",
            "dpi": DPI,
        },
        "question": question,
        "answer": answer,
        "answer_type": answer_type,
        "difficulty": difficulty,
        "domain": domain,
        "visual_data": visual_data or {},
    }


def _bar_chart(
    values: dict[str, int], title: str, highlight: str | None = None
) -> Image.Image:
    image, draw = _image()
    _center_text(draw, 70, title, 46)
    chart_left, chart_top = 150, 260
    chart_width, chart_height = 724, 560
    draw.line(
        [(chart_left, chart_top), (chart_left, chart_top + chart_height)],
        fill=INK,
        width=4,
    )
    draw.line(
        [
            (chart_left, chart_top + chart_height),
            (chart_left + chart_width, chart_top + chart_height),
        ],
        fill=INK,
        width=4,
    )
    highest = max(values.values())
    slot = chart_width / len(values)
    bar_width = slot * 0.55
    label_font = _font(30)
    value_font = _font(28)
    for index, (label, value) in enumerate(values.items()):
        height = (value / highest) * (chart_height - 60)
        x0 = chart_left + slot * index + (slot - bar_width) / 2
        x1 = x0 + bar_width
        y0 = chart_top + chart_height - height
        color = ACCENT if label == highlight else (108, 140, 186)
        draw.rectangle([x0, y0, x1, chart_top + chart_height], fill=color)
        draw.text(
            (x0 + (bar_width - draw.textlength(label, font=label_font)) / 2,
             chart_top + chart_height + 16),
            label,
            font=label_font,
            fill=INK,
        )
        value_text = str(value)
        draw.text(
            (x0 + (bar_width - draw.textlength(value_text, font=value_font)) / 2,
             y0 - 42),
            value_text,
            font=value_font,
            fill=MUTED,
        )
    return image


def _chart_highest() -> tuple[Image.Image, str]:
    values = {"Alpha": 30, "Beta": 55, "Gamma": 40, "Delta": 25}
    highest = max(values, key=values.get)
    return _bar_chart(values, "Quarterly sales by category", highest), highest


def _chart_lowest() -> tuple[Image.Image, str]:
    values = {"North": 48, "South": 22, "East": 61, "West": 35}
    lowest = min(values, key=values.get)
    return _bar_chart(values, "Regional inventory counts", lowest), lowest


def _document(title: str, identifier: str) -> Image.Image:
    image, draw = _image()
    draw.rectangle([120, 120, WIDTH - 120, HEIGHT - 120], outline=INK, width=4)
    _center_text(draw, 210, title, 62)
    draw.line([(180, 330), (WIDTH - 180, 330)], fill=MUTED, width=3)
    _center_text(draw, 420, "Reference code", 38, MUTED)
    _center_text(draw, 500, identifier, 84, ACCENT)
    for line in range(3):
        y = 700 + line * 54
        draw.rectangle([220, y, WIDTH - 220, y + 18], fill=(224, 224, 228))
    return image


def _shapes() -> Image.Image:
    image, draw = _image()
    draw.ellipse([150, 260, 560, 670], fill=ACCENT)
    draw.rectangle([680, 420, 900, 640], fill=(70, 120, 180))
    draw.polygon([(430, 760), (330, 930), (530, 930)], fill=(90, 160, 110))
    return image


def _spatial() -> Image.Image:
    image, draw = _image()
    draw.ellipse([120, 400, 360, 640], fill=ACCENT)
    draw.rectangle([700, 380, 940, 620], fill=(70, 120, 180))
    return image


def _pattern() -> Image.Image:
    image, draw = _image()
    columns, rows = 4, 3
    cell_w = (WIDTH - 200) / columns
    cell_h = (HEIGHT - 240) / rows
    triangles = 0
    for row in range(rows):
        for col in range(columns):
            cx = 100 + cell_w * col + cell_w / 2
            cy = 120 + cell_h * row + cell_h / 2
            if (row + col) % 2 == 0:
                draw.polygon(
                    [
                        (cx, cy - 70),
                        (cx - 80, cy + 70),
                        (cx + 80, cy + 70),
                    ],
                    fill=(90, 160, 110),
                )
                triangles += 1
            else:
                draw.ellipse(
                    [cx - 70, cy - 70, cx + 70, cy + 70], fill=(108, 140, 186)
                )
    return image


def build_challenges() -> list[dict[str, Any]]:
    highest_chart, highest = _chart_highest()
    lowest_chart, lowest = _chart_lowest()
    invoice = _document("INVOICE", "INV-2841")
    receipt = _document("RECEIPT", "RC-7715")
    shapes = _shapes()
    spatial = _spatial()
    pattern = _pattern()

    return [
        _challenge(
            highest_chart,
            question="Which category has the highest sales in the chart?",
            answer=highest,
            answer_type="string",
            difficulty="easy",
            domain="chart_reasoning",
            visual_data={"chart_type": "bar", "metric": "sales"},
        ),
        _challenge(
            lowest_chart,
            question="Which region has the lowest count in the chart?",
            answer=lowest,
            answer_type="string",
            difficulty="medium",
            domain="chart_reasoning",
            visual_data={"chart_type": "bar", "metric": "inventory"},
        ),
        _challenge(
            invoice,
            question="What is the reference code printed on the document?",
            answer="INV-2841",
            answer_type="string",
            difficulty="easy",
            domain="ocr",
            visual_data={"document_type": "invoice"},
        ),
        _challenge(
            receipt,
            question="What is the reference code printed on the document?",
            answer="RC-7715",
            answer_type="string",
            difficulty="medium",
            domain="ocr",
            visual_data={"document_type": "receipt"},
        ),
        _challenge(
            shapes,
            question="What is the shape of the large red object?",
            answer="circle",
            answer_type="string",
            difficulty="easy",
            domain="object_recognition",
            visual_data={"objects": ["circle", "square", "triangle"]},
        ),
        _challenge(
            shapes,
            question="How many shapes are visible in the image?",
            answer=3,
            answer_type="integer",
            difficulty="easy",
            domain="object_recognition",
            visual_data={"objects": ["circle", "square", "triangle"]},
        ),
        _challenge(
            spatial,
            question="Is the red circle positioned to the left of the blue square?",
            answer=True,
            answer_type="boolean",
            difficulty="medium",
            domain="spatial_reasoning",
            visual_data={"relation": "left_of"},
        ),
        _challenge(
            spatial,
            question="Is the blue square positioned to the left of the red circle?",
            answer=False,
            answer_type="boolean",
            difficulty="hard",
            domain="spatial_reasoning",
            visual_data={"relation": "left_of"},
        ),
        _challenge(
            pattern,
            question="How many triangles are present in the grid?",
            answer=6,
            answer_type="integer",
            difficulty="medium",
            domain="pattern_recognition",
            visual_data={"grid": [4, 3], "alternating": True},
        ),
        _challenge(
            pattern,
            question="Does the grid alternate between triangles and circles?",
            answer=True,
            answer_type="boolean",
            difficulty="hard",
            domain="pattern_recognition",
            visual_data={"grid": [4, 3], "alternating": True},
        ),
    ]


def main() -> None:
    default_out = Path(__file__).resolve().parent.parent / "data" / "demo_challenges.json"
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--out",
        type=Path,
        default=default_out,
        help=f"Output JSON path (default: {default_out})",
    )
    args = parser.parse_args()

    challenges = build_challenges()
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(
        json.dumps({"challenges": challenges}, indent=2), encoding="utf-8"
    )
    print(f"Wrote {len(challenges)} demo challenges to {args.out}")


if __name__ == "__main__":
    main()
