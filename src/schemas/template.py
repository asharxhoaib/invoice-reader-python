"""Vendor template schemas."""

from __future__ import annotations

import uuid
from datetime import datetime

from pydantic import BaseModel, Field

from src.schemas.common import ORMModel


class TemplateFieldCreate(BaseModel):
    field_name: str = Field(min_length=1, max_length=128)
    anchor: str | None = None
    hint: str | None = None


class TemplateCreate(BaseModel):
    vendor_name: str = Field(min_length=1, max_length=512)
    field_positions: dict = Field(default_factory=dict)
    fields: list[TemplateFieldCreate] = Field(default_factory=list)


class TemplateFieldResponse(ORMModel):
    id: uuid.UUID
    field_name: str
    anchor: str | None
    hint: str | None


class TemplateResponse(ORMModel):
    id: uuid.UUID
    vendor_name: str
    field_positions: dict
    sample_count: int
    fields: list[TemplateFieldResponse] = []
    created_at: datetime
