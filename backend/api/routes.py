"""
FastAPI routes:
  POST /generate   — upload CSV + prompt, kick off background generation
  GET  /status/{id} — poll job status
  GET  /download/{id} — stream finished file
"""

from __future__ import annotations

import asyncio
from typing import Literal

from fastapi import APIRouter, BackgroundTasks, File, Form, HTTPException, UploadFile
from fastapi.responses import Response, StreamingResponse
from pydantic import BaseModel

from ..pipeline.analyzer import analyze, load_csv
from ..pipeline.planner import build_report_plan
from ..renderers.latex_renderer import render_pdf
from ..renderers.pptx_renderer import render_pptx
from .jobs import Job, JobStatus, create_job, get_job, update_job

router = APIRouter()

OutputFormat = Literal["pptx", "pdf"]


class GenerateResponse(BaseModel):
    job_id: str
    status: str


class StatusResponse(BaseModel):
    job_id: str
    status: JobStatus
    error: str | None = None


def _run_generation(job: Job, csv_bytes: bytes, filename: str, prompt: str,
                    fmt: OutputFormat, openai_api_key: str) -> None:
    """Blocking function executed in a thread pool by BackgroundTasks."""
    try:
        job.status = JobStatus.running
        update_job(job)

        df = load_csv(csv_bytes, filename)
        data_context = analyze(df, filename)
        plan = build_report_plan(prompt, data_context, openai_api_key)

        if fmt == "pptx":
            output = render_pptx(plan, df)
            job.content_type = "application/vnd.openxmlformats-officedocument.presentationml.presentation"
            job.filename = f"{plan.title[:40]}.pptx"
        else:
            output = render_pdf(plan, df)
            job.content_type = "application/pdf"
            job.filename = f"{plan.title[:40]}.pdf"

        job.output_bytes = output
        job.status = JobStatus.done

    except Exception as exc:  # noqa: BLE001
        job.status = JobStatus.failed
        job.error = str(exc)

    update_job(job)


@router.post("/generate", response_model=GenerateResponse)
async def generate(
    background_tasks: BackgroundTasks,
    file: UploadFile = File(..., description="CSV data file"),
    prompt: str = Form(..., description="Natural language description of the desired report"),
    format: OutputFormat = Form("pptx", description="Output format: 'pptx' or 'pdf'"),
    openai_api_key: str = Form(..., description="OpenAI API key"),
) -> GenerateResponse:
    if not file.filename or not file.filename.endswith(".csv"):
        raise HTTPException(status_code=400, detail="Only .csv files are accepted.")

    csv_bytes = await file.read()
    if len(csv_bytes) > 20 * 1024 * 1024:  # 20 MB guard
        raise HTTPException(status_code=413, detail="CSV file too large (max 20 MB).")

    job = create_job()
    background_tasks.add_task(
        _run_generation,
        job, csv_bytes, file.filename, prompt, format, openai_api_key,
    )

    return GenerateResponse(job_id=job.id, status=job.status)


@router.get("/status/{job_id}", response_model=StatusResponse)
async def status(job_id: str) -> StatusResponse:
    job = get_job(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Job not found.")
    return StatusResponse(job_id=job.id, status=job.status, error=job.error)


@router.get("/download/{job_id}")
async def download(job_id: str) -> Response:
    job = get_job(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Job not found.")
    if job.status == JobStatus.failed:
        raise HTTPException(status_code=500, detail=f"Generation failed: {job.error}")
    if job.status != JobStatus.done:
        raise HTTPException(status_code=202, detail="Job not finished yet.")

    return Response(
        content=job.output_bytes,
        media_type=job.content_type,
        headers={"Content-Disposition": f'attachment; filename="{job.filename}"'},
    )
