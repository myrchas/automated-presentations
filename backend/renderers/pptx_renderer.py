"""
Renders a ReportPlan into a PowerPoint (.pptx) file using python-pptx.
Each slide type has its own render function that writes to a slide object.
"""

from __future__ import annotations

import io
from pathlib import Path
from typing import Callable

import pandas as pd
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.text import PP_ALIGN
from pptx.util import Cm, Pt

from ..pipeline.chart_builder import render_chart
from ..pipeline.schema import (
    AnySlide,
    ChartSlide,
    ExecutiveSummarySlide,
    KPIGridSlide,
    ReportPlan,
    SlideType,
    TableSlide,
    TextSlide,
)

# ── Colour palette ──────────────────────────────────────────────────────────
BRAND_BLUE = RGBColor(0x1D, 0x4E, 0xD8)   # blue-700
BRAND_DARK = RGBColor(0x11, 0x18, 0x27)   # gray-900
ACCENT_GRAY = RGBColor(0x6B, 0x72, 0x80)  # gray-500
WHITE = RGBColor(0xFF, 0xFF, 0xFF)
LIGHT_GRAY = RGBColor(0xF3, 0xF4, 0xF6)   # gray-100
TABLE_HEADER_BG = RGBColor(0x1D, 0x4E, 0xD8)
TABLE_ALT_BG = RGBColor(0xEF, 0xF6, 0xFF)  # blue-50

# ── Slide dimensions (widescreen 16:9) ──────────────────────────────────────
SLIDE_W = Cm(33.87)
SLIDE_H = Cm(19.05)

# Layout regions (in cm)
TITLE_TOP = Cm(0.6)
TITLE_H = Cm(1.6)
CONTENT_TOP = Cm(2.4)
CONTENT_H = Cm(15.6)
MARGIN_L = Cm(1.6)
MARGIN_R = Cm(1.6)
CONTENT_W = SLIDE_W - MARGIN_L - MARGIN_R


# ── Helpers ──────────────────────────────────────────────────────────────────

def _blank_slide(prs: Presentation) -> object:
    """Add a blank slide (layout index 6 is always blank in default themes)."""
    blank_layout = prs.slide_layouts[6]
    return prs.slides.add_slide(blank_layout)


def _add_rect(slide, left, top, width, height, fill: RGBColor | None = None, line: bool = False):
    shape = slide.shapes.add_shape(
        1,  # MSO_SHAPE_TYPE.RECTANGLE
        left, top, width, height,
    )
    shape.line.fill.background()
    if not line:
        shape.line.fill.background()
        shape.line.width = 0
    if fill:
        shape.fill.solid()
        shape.fill.fore_color.rgb = fill
    else:
        shape.fill.background()
    return shape


def _add_textbox(slide, left, top, width, height, text: str, font_size: int,
                 bold: bool = False, color: RGBColor = BRAND_DARK,
                 align=PP_ALIGN.LEFT, wrap: bool = True) -> None:
    txBox = slide.shapes.add_textbox(left, top, width, height)
    tf = txBox.text_frame
    tf.word_wrap = wrap
    p = tf.paragraphs[0]
    p.alignment = align
    run = p.add_run()
    run.text = text
    run.font.size = Pt(font_size)
    run.font.bold = bold
    run.font.color.rgb = color


def _slide_header(slide, title: str, subtitle: str = "") -> None:
    """Blue accent bar + slide title."""
    # Blue left accent bar
    _add_rect(slide, Cm(0), TITLE_TOP, Cm(0.4), TITLE_H + Cm(0.2), fill=BRAND_BLUE)
    # Title text
    _add_textbox(
        slide, Cm(0.8), TITLE_TOP, CONTENT_W + MARGIN_L - Cm(0.8), TITLE_H,
        title, font_size=20, bold=True, color=BRAND_DARK,
    )
    if subtitle:
        _add_textbox(
            slide, Cm(0.8), TITLE_TOP + TITLE_H - Cm(0.1),
            CONTENT_W + MARGIN_L - Cm(0.8), Cm(0.8),
            subtitle, font_size=10, color=ACCENT_GRAY,
        )


# ── Cover slide ──────────────────────────────────────────────────────────────

def _render_cover(prs: Presentation, plan: ReportPlan) -> None:
    slide = _blank_slide(prs)
    # Full blue background
    _add_rect(slide, 0, 0, SLIDE_W, SLIDE_H, fill=BRAND_BLUE)
    # White title
    _add_textbox(
        slide, Cm(2), Cm(6), SLIDE_W - Cm(4), Cm(3),
        plan.title, font_size=36, bold=True, color=WHITE, align=PP_ALIGN.CENTER,
    )
    # Subtitle
    _add_textbox(
        slide, Cm(2), Cm(9.5), SLIDE_W - Cm(4), Cm(2),
        plan.subtitle, font_size=16, color=RGBColor(0xBF, 0xDB, 0xFE),  # blue-200
        align=PP_ALIGN.CENTER,
    )


# ── Executive summary slide ──────────────────────────────────────────────────

def _render_executive_summary(prs: Presentation, slide_spec: ExecutiveSummarySlide) -> None:
    slide = _blank_slide(prs)
    _slide_header(slide, "Executive Summary")

    # Headline box
    headline_top = CONTENT_TOP
    headline_h = Cm(2.8)
    _add_rect(slide, MARGIN_L, headline_top, CONTENT_W, headline_h, fill=LIGHT_GRAY)
    _add_textbox(
        slide, MARGIN_L + Cm(0.4), headline_top + Cm(0.3),
        CONTENT_W - Cm(0.8), headline_h,
        slide_spec.headline, font_size=18, bold=True, color=BRAND_BLUE,
    )

    # Bullet points
    bullet_top = headline_top + headline_h + Cm(0.5)
    bullet_h = Cm(1.4)
    for i, bullet in enumerate(slide_spec.bullets):
        top = bullet_top + i * bullet_h
        _add_textbox(
            slide, MARGIN_L + Cm(0.3), top, CONTENT_W - Cm(0.6), bullet_h,
            f"• {bullet}", font_size=13, color=BRAND_DARK,
        )


# ── Chart slide ──────────────────────────────────────────────────────────────

def _render_chart(prs: Presentation, slide_spec: ChartSlide, df: pd.DataFrame) -> None:
    slide = _blank_slide(prs)
    _slide_header(slide, slide_spec.title)

    png_bytes = render_chart(slide_spec, df)
    img_stream = io.BytesIO(png_bytes)

    # Image area
    img_top = CONTENT_TOP
    img_h = Cm(13.0)
    img_w = CONTENT_W
    slide.shapes.add_picture(img_stream, MARGIN_L, img_top, img_w, img_h)

    # Insight caption
    caption_top = img_top + img_h + Cm(0.2)
    _add_textbox(
        slide, MARGIN_L, caption_top, CONTENT_W, Cm(1.0),
        f"💡 {slide_spec.insight}", font_size=10, color=ACCENT_GRAY,
    )


# ── Table slide ──────────────────────────────────────────────────────────────

def _render_table(prs: Presentation, slide_spec: TableSlide, df: pd.DataFrame) -> None:
    slide = _blank_slide(prs)
    _slide_header(slide, slide_spec.title)

    # Filter & sort data
    valid_cols = [c for c in slide_spec.columns if c in df.columns]
    tbl_df = df[valid_cols].copy()
    if slide_spec.sort_by and slide_spec.sort_by in tbl_df.columns:
        tbl_df = tbl_df.sort_values(slide_spec.sort_by, ascending=slide_spec.sort_ascending)
    tbl_df = tbl_df.head(slide_spec.max_rows)

    rows = len(tbl_df) + 1  # +1 for header
    cols = len(valid_cols)
    if cols == 0:
        return

    col_w = int(CONTENT_W / cols)
    row_h = Cm(0.8)
    table_top = CONTENT_TOP

    tbl = slide.shapes.add_table(rows, cols, MARGIN_L, table_top, CONTENT_W, row_h * rows).table

    # Header row
    for j, col_name in enumerate(valid_cols):
        cell = tbl.cell(0, j)
        cell.text = col_name
        cell.fill.solid()
        cell.fill.fore_color.rgb = TABLE_HEADER_BG
        p = cell.text_frame.paragraphs[0]
        p.alignment = PP_ALIGN.CENTER
        run = p.runs[0]
        run.font.color.rgb = WHITE
        run.font.bold = True
        run.font.size = Pt(10)

    # Data rows
    for i, (_, row) in enumerate(tbl_df.iterrows()):
        for j, col_name in enumerate(valid_cols):
            cell = tbl.cell(i + 1, j)
            val = row[col_name]
            if pd.isna(val):
                cell.text = "—"
            elif isinstance(val, float):
                cell.text = f"{val:,.2f}"
            else:
                cell.text = str(val)
            if i % 2 == 1:
                cell.fill.solid()
                cell.fill.fore_color.rgb = TABLE_ALT_BG
            p = cell.text_frame.paragraphs[0]
            p.alignment = PP_ALIGN.CENTER
            if p.runs:
                p.runs[0].font.size = Pt(9)

    if slide_spec.insight:
        insight_top = table_top + row_h * rows + Cm(0.3)
        _add_textbox(
            slide, MARGIN_L, insight_top, CONTENT_W, Cm(1.0),
            f"💡 {slide_spec.insight}", font_size=10, color=ACCENT_GRAY,
        )


# ── Text slide ───────────────────────────────────────────────────────────────

def _render_text(prs: Presentation, slide_spec: TextSlide) -> None:
    slide = _blank_slide(prs)
    _slide_header(slide, slide_spec.title)
    _add_textbox(
        slide, MARGIN_L, CONTENT_TOP, CONTENT_W, CONTENT_H,
        slide_spec.body, font_size=13, color=BRAND_DARK, wrap=True,
    )


# ── KPI Grid slide ────────────────────────────────────────────────────────────

def _render_kpi_grid(prs: Presentation, slide_spec: KPIGridSlide) -> None:
    slide = _blank_slide(prs)
    _slide_header(slide, slide_spec.title)

    kpis = slide_spec.kpis
    n = len(kpis)
    cols = min(n, 3)
    rows = (n + cols - 1) // cols

    card_w = CONTENT_W / cols - Cm(0.4)
    card_h = Cm(4.5)
    card_margin = Cm(0.4)

    for idx, kpi in enumerate(kpis):
        col_i = idx % cols
        row_i = idx // cols
        left = MARGIN_L + col_i * (card_w + card_margin)
        top = CONTENT_TOP + row_i * (card_h + card_margin)

        _add_rect(slide, left, top, card_w, card_h, fill=LIGHT_GRAY)
        # KPI value (large)
        _add_textbox(
            slide, left + Cm(0.3), top + Cm(0.5), card_w - Cm(0.6), Cm(2.0),
            kpi.value, font_size=28, bold=True, color=BRAND_BLUE, align=PP_ALIGN.CENTER,
        )
        # Label
        _add_textbox(
            slide, left + Cm(0.3), top + Cm(2.4), card_w - Cm(0.6), Cm(0.9),
            kpi.label, font_size=11, color=BRAND_DARK, align=PP_ALIGN.CENTER,
        )
        # Delta
        if kpi.delta:
            delta_color = RGBColor(0x16, 0xA3, 0x4A) if kpi.delta.startswith("+") else RGBColor(0xDC, 0x26, 0x26)
            _add_textbox(
                slide, left + Cm(0.3), top + Cm(3.3), card_w - Cm(0.6), Cm(0.7),
                kpi.delta, font_size=10, color=delta_color, align=PP_ALIGN.CENTER,
            )


# ── Public API ────────────────────────────────────────────────────────────────

def render_pptx(plan: ReportPlan, df: pd.DataFrame) -> bytes:
    """
    Render *plan* into a PowerPoint presentation and return the bytes.
    """
    prs = Presentation()
    prs.slide_width = SLIDE_W
    prs.slide_height = SLIDE_H

    _render_cover(prs, plan)

    for slide_spec in plan.slides:
        stype = slide_spec.type
        if stype == SlideType.executive_summary:
            _render_executive_summary(prs, slide_spec)
        elif stype == SlideType.chart:
            _render_chart(prs, slide_spec, df)
        elif stype == SlideType.table:
            _render_table(prs, slide_spec, df)
        elif stype == SlideType.text:
            _render_text(prs, slide_spec)
        elif stype == SlideType.kpi_grid:
            _render_kpi_grid(prs, slide_spec)

    buf = io.BytesIO()
    prs.save(buf)
    buf.seek(0)
    return buf.read()
