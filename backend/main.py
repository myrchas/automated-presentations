"""
FastAPI application entry point.
Run with:  uvicorn backend.main:app --reload
Opens at:  http://localhost:8000
"""

import os
import tempfile
from pathlib import Path

# Give matplotlib a writable cache dir if the default isn't writable
if not os.access(Path.home() / ".matplotlib", os.W_OK):
    os.environ.setdefault("MPLCONFIGDIR", tempfile.mkdtemp(prefix="mpl_"))

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from .api.routes import router

_STATIC_DIR  = Path(__file__).parent.parent / "frontend" / "static"
_SAMPLE_DIR  = Path(__file__).parent.parent / "sample_data"

app = FastAPI(
    title="Automated Business Report Generator",
    description="Upload a CSV + prompt → get a polished PowerPoint or PDF report.",
    version="0.1.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(router, prefix="/api")

# Serve the static HTML frontend
app.mount("/static", StaticFiles(directory=str(_STATIC_DIR)), name="static")

# Serve sample datasets for download/preload
app.mount("/samples", StaticFiles(directory=str(_SAMPLE_DIR)), name="samples")


@app.get("/health")
async def health() -> dict:
    return {"status": "ok"}


@app.get("/")
async def index() -> FileResponse:
    return FileResponse(str(_STATIC_DIR / "index.html"))
