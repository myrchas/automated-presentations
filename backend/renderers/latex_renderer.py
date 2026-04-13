"""
Renders a ReportPlan to PDF via:
  1. Jinja2 → fills report.tex.j2 with slide content
  2. tectonic → compiles the .tex file to PDF (self-contained, no TeX Live needed)

The LLM never writes LaTeX. Jinja2 inserts only escaped strings and pre-rendered chart PNGs.
"""

from __future__ import annotations

import re
import shutil
import subprocess
import tempfile
from pathlib import Path

import pandas as pd
from jinja2 import Environment, FileSystemLoader, select_autoescape

from ..pipeline.chart_builder import render_chart_to_file
from ..pipeline.schema import (
    AnySlide,
    ChartSlide,
    ReportPlan,
    SlideType,
    TableSlide,
)

_TEMPLATES_DIR = Path(__file__).parent.parent / "templates"


# ── LaTeX escaping ────────────────────────────────────────────────────────────

_TEX_SPECIAL = {
    "&": r"\&",
    "%": r"\%",
    "$": r"\$",
    "#": r"\#",
    "_": r"\_",
    "{": r"\{",
    "}": r"\}",
    "~": r"\textasciitilde{}",
    "^": r"\^{}",
    "\\": r"\textbackslash{}",
}
_TEX_RE = re.compile("|".join(re.escape(k) for k in _TEX_SPECIAL))


def _tex_escape(value: object) -> str:
    if value is None:
        return ""
    text = str(value)
    return _TEX_RE.sub(lambda m: _TEX_SPECIAL[m.group()], text)


# ── Slide context builders ────────────────────────────────────────────────────

def _build_table_context(slide: TableSlide, df: pd.DataFrame) -> dict:
    valid_cols = [c for c in slide.columns if c in df.columns]
    tbl_df = df[valid_cols].copy()
    if slide.sort_by and slide.sort_by in tbl_df.columns:
        tbl_df = tbl_df.sort_values(slide.sort_by, ascending=slide.sort_ascending)
    tbl_df = tbl_df.head(slide.max_rows)

    rows = []
    for _, row in tbl_df.iterrows():
        formatted = []
        for col in valid_cols:
            val = row[col]
            if hasattr(val, "item"):
                val = val.item()
            if val != val:  # NaN check
                formatted.append("—")
            elif isinstance(val, float):
                formatted.append(f"{val:,.2f}")
            else:
                formatted.append(str(val))
        rows.append(formatted)

    return {"columns": valid_cols, "table_rows": rows}


def _build_slide_contexts(
    plan: ReportPlan, df: pd.DataFrame, work_dir: Path
) -> list[dict]:
    """Convert each slide spec into a template-friendly dict."""
    contexts = []
    chart_dir = work_dir / "charts"
    chart_dir.mkdir(exist_ok=True)

    for slide in plan.slides:
        ctx: dict = {"type": slide.type, **slide.model_dump()}

        if slide.type == SlideType.chart:
            png_path = render_chart_to_file(slide, df, chart_dir)
            # tectonic expects a path relative to the .tex file directory
            ctx["chart_image"] = str(png_path.resolve())

        elif slide.type == SlideType.table:
            ctx.update(_build_table_context(slide, df))

        contexts.append(ctx)

    return contexts


# ── Jinja2 environment ────────────────────────────────────────────────────────

def _make_env() -> Environment:
    env = Environment(
        loader=FileSystemLoader(str(_TEMPLATES_DIR)),
        autoescape=False,  # LaTeX is not HTML; we escape manually via tex_escape
        variable_start_string="{{",
        variable_end_string="}}",
        block_start_string="{%",
        block_end_string="%}",
        comment_start_string="{#",
        comment_end_string="#}",
        keep_trailing_newline=True,
    )
    env.filters["tex_escape"] = _tex_escape
    env.globals["min"] = min
    return env


# ── PDF compilation ───────────────────────────────────────────────────────────

def _find_tectonic() -> str:
    tectonic = shutil.which("tectonic")
    if tectonic:
        return tectonic
    # Common Homebrew / cargo install locations
    for candidate in [
        Path.home() / ".cargo/bin/tectonic",
        Path("/opt/homebrew/bin/tectonic"),
        Path("/usr/local/bin/tectonic"),
    ]:
        if candidate.exists():
            return str(candidate)
    raise FileNotFoundError(
        "tectonic not found. Install it with: brew install tectonic  or  cargo install tectonic"
    )


def _compile_pdf(tex_path: Path) -> Path:
    tectonic = _find_tectonic()
    result = subprocess.run(
        [tectonic, "--keep-logs", str(tex_path)],
        cwd=tex_path.parent,
        capture_output=True,
        text=True,
        timeout=120,
    )
    if result.returncode != 0:
        raise RuntimeError(
            f"tectonic failed (exit {result.returncode}):\n"
            f"STDOUT:\n{result.stdout}\nSTDERR:\n{result.stderr}"
        )
    pdf_path = tex_path.with_suffix(".pdf")
    if not pdf_path.exists():
        raise FileNotFoundError(f"tectonic ran but no PDF found at {pdf_path}")
    return pdf_path


# ── Public API ────────────────────────────────────────────────────────────────

def render_pdf(plan: ReportPlan, df: pd.DataFrame) -> bytes:
    """
    Render *plan* to a PDF and return the bytes.
    Uses a temporary directory that is cleaned up afterward.
    """
    env = _make_env()
    template = env.get_template("report.tex.j2")

    with tempfile.TemporaryDirectory(prefix="autopres_") as tmp:
        work_dir = Path(tmp)
        slide_contexts = _build_slide_contexts(plan, df, work_dir)

        tex_content = template.render(
            report={"title": plan.title, "subtitle": plan.subtitle, "slides": slide_contexts}
        )

        tex_path = work_dir / "report.tex"
        tex_path.write_text(tex_content, encoding="utf-8")

        pdf_path = _compile_pdf(tex_path)
        return pdf_path.read_bytes()
