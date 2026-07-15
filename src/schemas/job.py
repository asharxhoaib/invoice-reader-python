"""Processing job + stats schemas."""

from __future__ import annotations

import uuid
from datetime import datetime

from pydantic import BaseModel

from src.models.job import JobStatus
from src.schemas.common import ORMModel


class JobResponse(ORMModel):
    id: uuid.UUID
    kind: str
    status: JobStatus
    total: int
    processed: int
    failed: int
    error: str | None
    created_at: datetime
    updated_at: datetime


class BatchUploadResponse(BaseModel):
    job_id: uuid.UUID
    invoice_ids: list[uuid.UUID]
    total: int


class StatsResponse(BaseModel):
    total_invoices: int
    by_status: dict[str, int]
    total_extracted_amount: float
    average_confidence: float
    fields_corrected: int
    correction_rate: float
