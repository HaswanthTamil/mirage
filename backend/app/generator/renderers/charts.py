"""Matplotlib-based chart renderer."""

from __future__ import annotations

import textwrap
import threading

import matplotlib

matplotlib.use("Agg", force=True)

import numpy as np
from matplotlib.backends.backend_agg import FigureCanvasAgg
from matplotlib.figure import Figure
from PIL import Image

from ..schemas.charts import ChartVisualData
from ._draw import PALETTE_ORDER, resolve_color

CANVAS_SIZE = 1024
FIGURE_DPI = 100
INK = "#28302e"
MUTED = "#59635f"
GRID = "#dedbd2"
BACKGROUND = "#ffffff"
_RENDER_LOCK = threading.Lock()


class ChartRenderer:
    """Render the user-supplied chart specification exactly once."""

    def render(self, visual_data: ChartVisualData) -> Image.Image:
        if isinstance(visual_data, dict):
            visual_data = ChartVisualData.model_validate(visual_data)
        # Matplotlib keeps global font/cache state; serialize figure rendering
        # while still allowing OCR/Pillow domains to render concurrently.
        with _RENDER_LOCK:
            return self._render(visual_data)

    def _render(self, visual_data: ChartVisualData) -> Image.Image:
        series = visual_data.series
        categories = [label for label, _ in series]
        values = [value for _, value in series]

        colors = (
            [resolve_color(color) for color in visual_data.colors]
            if visual_data.colors
            else list(PALETTE_ORDER)
        )
        colors = [colors[index % len(colors)] for index in range(len(series))]

        figure = Figure(
            figsize=(CANVAS_SIZE / FIGURE_DPI, CANVAS_SIZE / FIGURE_DPI),
            dpi=FIGURE_DPI,
            facecolor=BACKGROUND,
        )
        canvas = FigureCanvasAgg(figure)
        axes = figure.add_subplot(111)
        axes.set_facecolor(BACKGROUND)

        chart_type = visual_data.chart_type
        if chart_type == "pie":
            self._draw_pie(axes, categories, values, colors)
        else:
            self._draw_cartesian(
                axes,
                chart_type,
                categories,
                values,
                colors,
                x_label=visual_data.x_label,
                y_label=visual_data.y_label,
            )

        title = textwrap.fill(visual_data.title.strip(), 46) if visual_data.title.strip() else ""
        if title:
            figure.subplots_adjust(left=0.13, right=0.92, top=0.85, bottom=0.13)
            axes.set_title(
                title,
                fontsize=28,
                color=INK,
                pad=18,
                fontweight="bold",
                loc="center",
            )
        else:
            figure.subplots_adjust(left=0.13, right=0.92, top=0.93, bottom=0.13)

        canvas.draw()
        pixels = np.asarray(canvas.buffer_rgba())
        return Image.fromarray(pixels.copy(), mode="RGBA")

    def _style_axes(self, axes) -> None:
        axes.tick_params(axis="both", labelsize=18, colors=MUTED)
        for side in ("top", "right"):
            axes.spines[side].set_visible(False)
        for side in ("left", "bottom"):
            axes.spines[side].set_color(MUTED)
            axes.spines[side].set_linewidth(1.6)
        axes.grid(True, axis="y", color=GRID, linewidth=1.1, alpha=0.95)
        axes.set_axisbelow(True)

    def _draw_cartesian(
        self,
        axes,
        chart_type: str,
        categories: list[str],
        values: list[float],
        colors: list[str],
        *,
        x_label: str,
        y_label: str,
    ) -> None:
        positions = list(range(len(values)))
        if chart_type == "bar":
            axes.bar(
                positions,
                values,
                color=colors,
                edgecolor="#20282b",
                linewidth=1.2,
                width=0.72,
            )
        elif chart_type == "histogram":
            axes.bar(
                positions,
                values,
                color=colors,
                edgecolor="#20282b",
                linewidth=1.2,
                width=0.92,
                align="center",
            )
        elif chart_type == "line":
            axes.plot(
                positions,
                values,
                color=resolve_color("sage"),
                linewidth=4,
                marker="o",
                markersize=11,
                markerfacecolor=BACKGROUND,
                markeredgewidth=3,
                zorder=3,
            )
        elif chart_type == "scatter":
            axes.scatter(
                positions,
                values,
                s=260,
                c=colors,
                edgecolors="#20282b",
                linewidths=2,
                zorder=3,
            )
        else:  # pragma: no cover - chart_type is validated by the schema
            raise ValueError(f"Unsupported chart type {chart_type!r}")

        labels = [
            textwrap.fill(label, 14) if len(label) > 14 else label
            for label in categories
        ]
        axes.set_xticks(positions)
        axes.set_xticklabels(labels, fontsize=17, color=MUTED)
        if len(categories) > 6:
            for label in axes.get_xticklabels():
                label.set_rotation(30)
                label.set_ha("right")

        if len(positions) == 1:
            axes.set_xlim(-0.5, 0.5)
        else:
            axes.set_xlim(-0.6, len(positions) - 0.4)
            axes.margins(x=0.02)

        self._style_axes(axes)
        if x_label.strip():
            axes.set_xlabel(
                textwrap.fill(x_label.strip(), 30),
                fontsize=20,
                color=MUTED,
                labelpad=10,
            )
        if y_label.strip():
            axes.set_ylabel(
                textwrap.fill(y_label.strip(), 30),
                fontsize=20,
                color=MUTED,
                labelpad=12,
            )

    def _draw_pie(
        self,
        axes,
        categories: list[str],
        values: list[float],
        colors: list[str],
    ) -> None:
        axes.pie(
            values,
            labels=[
                textwrap.fill(label, 16) if len(label) > 16 else label
                for label in categories
            ],
            colors=colors,
            startangle=90,
            counterclock=False,
            wedgeprops={"linewidth": 2.0, "edgecolor": BACKGROUND},
            textprops={"fontsize": 18, "color": MUTED},
        )
        axes.axis("equal")
