# ReportGen — Automated Business Report Generator

Upload a CSV + write a natural language prompt → get a polished **PowerPoint** or **PDF** report in seconds.

## How it works

```
Prompt + CSV  →  LLM (GPT-4o)  →  report_plan JSON  →  Deterministic renderer  →  PPTX or PDF
```

The LLM only decides *content and structure*. It never writes raw LaTeX or PPTX XML.
Charts are generated programmatically from the actual data — the LLM never fabricates values.

## Architecture

```
automated_presentations/
├── backend/
│   ├── pipeline/
│   │   ├── schema.py          # Pydantic ReportPlan model (slide types, chart types)
│   │   ├── analyzer.py        # CSV profiling → LLM context string
│   │   ├── planner.py         # LLM call → validated ReportPlan (retries once on failure)
│   │   └── chart_builder.py   # matplotlib PNG generation from ChartSlide specs
│   ├── renderers/
│   │   ├── pptx_renderer.py   # python-pptx slide assembly
│   │   └── latex_renderer.py  # Jinja2 template → tectonic → PDF
│   ├── templates/
│   │   └── report.tex.j2      # LaTeX Jinja2 template
│   ├── api/
│   │   ├── routes.py          # FastAPI endpoints: /generate, /status, /download
│   │   └── jobs.py            # In-memory job store
│   └── main.py                # FastAPI app + CORS
└── frontend/
    └── app/
        └── page.tsx           # Next.js 3-step UI
```

## Quick start

### Prerequisites

- Python 3.11+
- Node.js 18+
- [tectonic](https://tectonic-typesetting.github.io/) (for PDF output only)

```bash
# macOS
brew install tectonic
```

### Backend

```bash
cd automated_presentations
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
uvicorn backend.main:app --reload --port 8001
# API running at http://localhost:8001
```

### Frontend

```bash
cd frontend
npm install
npm run dev
# UI running at http://localhost:3000
```

Open [http://localhost:3000](http://localhost:3000), upload a CSV, enter a prompt and your OpenAI API key, choose a format, and click **Generate Report**.

## Supported slide types

| Type | Description |
|---|---|
| `executive_summary` | Headline + bullet points (always first) |
| `chart` | Bar, horizontal bar, line, pie, scatter, or area chart |
| `table` | Sortable data table with up to 30 rows |
| `text` | Free-form narrative text |
| `kpi_grid` | Grid of 2–6 KPI cards with optional delta indicators |

## Consistency guardrails

- LLM uses **structured output / JSON mode** — never free-form text
- `report_plan` validated with **Pydantic** before rendering; retries once on schema mismatch
- Charts built from **real CSV data** — LLM specifies column names, renderer does the math
- LaTeX template uses **Jinja2 macros** — LLM never writes raw LaTeX

## Extending

- **Add a slide type**: add a variant to `schema.py`, add a render function in `pptx_renderer.py` and `latex_renderer.py`, add a Jinja2 block in `report.tex.j2`
- **Add a chart type**: add a variant to `ChartType` in `schema.py` and a renderer in `chart_builder.py`
- **Persistent jobs**: swap `api/jobs.py` for a Redis-backed store + object storage (S3/R2) for output files
- **User accounts**: add an auth middleware layer in front of the FastAPI routes
