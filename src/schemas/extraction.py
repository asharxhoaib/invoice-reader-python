"""The structured contract the vision model must return (validated by Pydantic)."""

from __future__ import annotations

from datetime import date

from pydantic import BaseModel, Field, field_validator


class ExtractedLineItem(BaseModel):
    description: str = ""
    quantity: float = 1.0
    unit_price: float = 0.0
    amount: float = 0.0


class ExtractedInvoice(BaseModel):
    """Fields the model extracts from an invoice. All optional — invoices vary."""

    vendor_name: str | None = None
    vendor_address: str | None = None
    invoice_number: str | None = None
    invoice_date: date | None = None
    due_date: date | None = None
    line_items: list[ExtractedLineItem] = Field(default_factory=list)
    subtotal: float | None = None
    tax_amount: float | None = None
    tax_rate: float | None = None
    total: float | None = None
    currency: str | None = None
    payment_terms: str | None = None
    notes: str | None = None

    @field_validator("currency", mode="before")
    @classmethod
    def _upper_currency(cls, value: object) -> object:
        if isinstance(value, str) and value.strip():
            return value.strip().upper()[:3]
        return None

    @field_validator("invoice_date", "due_date", mode="before")
    @classmethod
    def _empty_date_to_none(cls, value: object) -> object:
        if value in ("", None):
            return None
        return value
