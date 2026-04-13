"""
Generates matplotlib chart PNGs from ChartSlide specifications and the source DataFrame.
Returns file paths or bytes depending on caller preference.
"""

from __future__ import annotations

import io
from pathlib import Path
from typing import Optional

import matplotlib
import matplotlib.pyplot as plt
import matplotlib.ticker as mticker
import pandas as pd

from .schema import ChartSlide, ChartType

matplotlib.use("Agg")  # non-interactive backend

# Visual style
PALETTE = [
    "#2563EB",  # blue-600
    "#16A34A",  # green-600
    "#DC2626",  # red-600
    "#D97706",  # amber-600
    "#7C3AED",  # violet-600
    "#0891B2",  # cyan-600
    "#DB2777",  # pink-600
    "#65A30D",  # lime-600
]
BG_COLOR = "#FFFFFF"
GRID_COLOR = "#E5E7EB"
TEXT_COLOR = "#111827"
FONT_FAMILY = "DejaVu Sans"

plt.rcParams.update(
    {
        "font.family": FONT_FAMILY,
        "axes.facecolor": BG_COLOR,
        "figure.facecolor": BG_COLOR,
        "axes.edgecolor": GRID_COLOR,
        "axes.labelcolor": TEXT_COLOR,
        "xtick.color": TEXT_COLOR,
        "ytick.color": TEXT_COLOR,
        "text.color": TEXT_COLOR,
        "axes.grid": True,
        "grid.color": GRID_COLOR,
        "grid.linestyle": "--",
        "grid.linewidth": 0.6,
    }
)

FIG_SIZE = (10, 5.5)
DPI = 150


def _prepare_data(df: pd.DataFrame, slide: ChartSlide) -> pd.DataFrame:
    """Aggregate the dataframe as specified by the slide config."""
    x_col = slide.x_column
    y_col = slide.y_column
    hue_col = slide.hue_column
    agg = slide.agg_func

    group_cols = [x_col] + ([hue_col] if hue_col else [])
    aggregated = df.groupby(group_cols, dropna=True)[y_col].agg(agg).reset_index()
    return aggregated


def _format_axis(ax: plt.Axes) -> None:
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)


def _render_bar(ax: plt.Axes, data: pd.DataFrame, slide: ChartSlide, horizontal: bool) -> None:
    x_col, y_col = slide.x_column, slide.y_column
    labels = data[x_col].astype(str)
    values = data[y_col]
    colors = [PALETTE[i % len(PALETTE)] for i in range(len(labels))]

    if horizontal:
        ax.barh(labels, values, color=colors)
        ax.set_xlabel(y_col)
        ax.set_ylabel(x_col)
    else:
        ax.bar(labels, values, color=colors)
        ax.set_xlabel(x_col)
        ax.set_ylabel(y_col)
        plt.setp(ax.get_xticklabels(), rotation=30, ha="right", fontsize=9)


def _render_line(ax: plt.Axes, data: pd.DataFrame, slide: ChartSlide) -> None:
    x_col, y_col, hue_col = slide.x_column, slide.y_column, slide.hue_column
    if hue_col and hue_col in data.columns:
        for i, (group, grp_data) in enumerate(data.groupby(hue_col)):
            ax.plot(
                grp_data[x_col].astype(str),
                grp_data[y_col],
                marker="o",
                label=str(group),
                color=PALETTE[i % len(PALETTE)],
                linewidth=2,
            )
        ax.legend(fontsize=9)
    else:
        ax.plot(
            data[x_col].astype(str),
            data[y_col],
            marker="o",
            color=PALETTE[0],
            linewidth=2,
        )
    plt.setp(ax.get_xticklabels(), rotation=30, ha="right", fontsize=9)
    ax.set_xlabel(x_col)
    ax.set_ylabel(y_col)


def _render_pie(ax: plt.Axes, data: pd.DataFrame, slide: ChartSlide) -> None:
    x_col, y_col = slide.x_column, slide.y_column
    labels = data[x_col].astype(str).tolist()
    values = data[y_col].tolist()
    colors = [PALETTE[i % len(PALETTE)] for i in range(len(labels))]
    wedges, texts, autotexts = ax.pie(
        values,
        labels=labels,
        colors=colors,
        autopct="%1.1f%%",
        startangle=90,
        pctdistance=0.82,
    )
    for at in autotexts:
        at.set_fontsize(9)
    ax.axis("equal")
    ax.grid(False)


def _render_scatter(ax: plt.Axes, data: pd.DataFrame, slide: ChartSlide) -> None:
    x_col, y_col = slide.x_column, slide.y_column
    ax.scatter(data[x_col], data[y_col], color=PALETTE[0], alpha=0.7, edgecolors="white", s=60)
    ax.set_xlabel(x_col)
    ax.set_ylabel(y_col)


def _render_area(ax: plt.Axes, data: pd.DataFrame, slide: ChartSlide) -> None:
    x_col, y_col = slide.x_column, slide.y_column
    ax.fill_between(
        data[x_col].astype(str),
        data[y_col],
        alpha=0.4,
        color=PALETTE[0],
    )
    ax.plot(data[x_col].astype(str), data[y_col], color=PALETTE[0], linewidth=2)
    plt.setp(ax.get_xticklabels(), rotation=30, ha="right", fontsize=9)
    ax.set_xlabel(x_col)
    ax.set_ylabel(y_col)


def render_chart(slide: ChartSlide, df: pd.DataFrame) -> bytes:
    """
    Render the chart described by *slide* against *df*.
    Returns PNG bytes.
    """
    data = _prepare_data(df, slide)

    fig, ax = plt.subplots(figsize=FIG_SIZE, dpi=DPI)
    ax.set_title(slide.title, fontsize=14, fontweight="bold", pad=12, color=TEXT_COLOR)

    chart_type = slide.chart_type
    if chart_type == ChartType.bar:
        _render_bar(ax, data, slide, horizontal=False)
    elif chart_type == ChartType.horizontal_bar:
        _render_bar(ax, data, slide, horizontal=True)
    elif chart_type == ChartType.line:
        _render_line(ax, data, slide)
    elif chart_type == ChartType.pie:
        _render_pie(ax, data, slide)
    elif chart_type == ChartType.scatter:
        _render_scatter(ax, data, slide)
    elif chart_type == ChartType.area:
        _render_area(ax, data, slide)

    _format_axis(ax)
    fig.tight_layout()

    buf = io.BytesIO()
    fig.savefig(buf, format="png", bbox_inches="tight")
    plt.close(fig)
    buf.seek(0)
    return buf.read()


def render_chart_to_file(slide: ChartSlide, df: pd.DataFrame, output_dir: Path) -> Path:
    """Save chart PNG to *output_dir* and return the path."""
    png_bytes = render_chart(slide, df)
    safe_title = "".join(c if c.isalnum() or c in "-_" else "_" for c in slide.title)
    path = output_dir / f"chart_{safe_title[:40]}.png"
    path.write_bytes(png_bytes)
    return path
