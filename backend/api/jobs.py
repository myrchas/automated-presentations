"""
In-memory job store for tracking generation jobs.
Each job has a status, and when done, holds the output bytes in memory.
For production, replace with Redis + object storage.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Optional


class JobStatus(str, Enum):
    pending = "pending"
    running = "running"
    done = "done"
    failed = "failed"


@dataclass
class Job:
    id: str
    status: JobStatus = JobStatus.pending
    output_bytes: bytes | None = None
    filename: str = "report"
    content_type: str = "application/octet-stream"
    error: str | None = None
    created_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))


_store: dict[str, Job] = {}


def create_job() -> Job:
    job = Job(id=str(uuid.uuid4()))
    _store[job.id] = job
    return job


def get_job(job_id: str) -> Job | None:
    return _store.get(job_id)


def update_job(job: Job) -> None:
    _store[job.id] = job
