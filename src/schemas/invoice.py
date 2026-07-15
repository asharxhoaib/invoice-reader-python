"""Invoice request/response schemas."""

from __future__ import annotations

import uuid
from datetime import date, datetime

from pydantic import BaseModel, Field

from src.models.invoice import InvoiceStatus
from src.schemas.common import ORMModel


class LineItemResponse(ORMModel):
    id: uuid.UUID
    position: int
    description: str
    quantity: float
    unit_price: float
    amount: float


class InvoiceResponse(ORMModel):
    id: uuid.UUID
    filename: str
    file_type: str
    status: InvoiceStatus
    source: str
    page_count: int
    error: str | None = None

    vendor_name: str | None = None
    vendor_address: str | None = None
    invoice_number: str | None = None
    invoice_date: date | None = None
    due_date: date | None = None
    subtotal: float | None = None
    tax_amount: float | None = None
    tax_rate: float | None = None
    total: float | None = None
    currency: str | None = None
    payment_terms: str | None = None
    notes: str | None = None

    confidence_score: float
    field_confidence: dict
    validation_flags: list
    created_at: datetime
    updated_at: datetime


class InvoiceDetail(InvoiceResponse):
    line_items: list[LineItemResponse] = []
    raw_text: str | None = None


class InvoiceUploadResponse(ORMModel):
    id: uuid.UUID
    filename: str
    status: InvoiceStatus


class CorrectionItem(BaseModel):
    field: str = Field(min_length=1, max_length=128)
    corrected_value: str | None = None


class CorrectionRequest(BaseModel):
    corrections: list[CorrectionItem] = Field(min_length=1)
