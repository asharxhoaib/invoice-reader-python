"""Invoice model — the extracted, structured representation of a document."""

from __future__ import annotations

import enum
import uuid
from datetime import date
from typing import TYPE_CHECKING

from sqlalchemy import Date, Float, ForeignKey, Integer, String, Text
from sqlalchemy import Enum as SAEnum
from sqlalchemy.orm import Mapped, mapped_column, relationship

from src.db.base import Base, TimestampMixin, UUIDMixin
from src.models._json import JSONType

if TYPE_CHECKING:
    from src.models.correction import Correction
    from src.models.line_item import LineItem


class InvoiceStatus(enum.StrEnum):
    PENDING = "pending"
    PROCESSING = "processing"
    EXTRACTED = "extracted"
    NEEDS_REVIEW = "needs_review"
    CORRECTED = "corrected"
    FAILED = "failed"
    DUPLICATE = "duplicate"


class Invoice(UUIDMixin, TimestampMixin, Base):
    __tablename__ = "invoices"

    api_key_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("api_keys.id", ondelete="CASCADE"), index=True, nullable=False
    )
    filename: Mapped[str] = mapped_column(String(512), nullable=False)
    file_type: Mapped[str] = mapped_column(String(32), nullable=False)
    storage_key: Mapped[str] = mapped_column(String(1024), nullable=False)
    status: Mapped[InvoiceStatus] = mapped_column(
        SAEnum(InvoiceStatus, name="invoice_status"),
        default=InvoiceStatus.PENDING,
        nullable=False,
    )
    source: Mapped[str] = mapped_column(String(32), default="vision", nullable=False)
    page_count: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    error: Mapped[str | None] = mapped_column(Text, nullable=True)

    # Extracted fields.
    vendor_name: Mapped[str | None] = mapped_column(String(512), index=True, nullable=True)
    vendor_address: Mapped[str | None] = mapped_column(Text, nullable=True)
    invoice_number: Mapped[str | None] = mapped_column(String(255), index=True, nullable=True)
    invoice_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    due_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    subtotal: Mapped[float | None] = mapped_column(Float, nullable=True)
    tax_amount: Mapped[float | None] = mapped_column(Float, nullable=True)
    tax_rate: Mapped[float | None] = mapped_column(Float, nullable=True)
    total: Mapped[float | None] = mapped_column(Float, nullable=True)
    currency: Mapped[str | None] = mapped_column(String(3), nullable=True)
    payment_terms: Mapped[str | None] = mapped_column(String(255), nullable=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)

    confidence_score: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    # Per-field confidence scores.
    field_confidence: Mapped[dict] = mapped_column(JSONType, default=dict, nullable=False)
    # Validation flags (e.g. totals mismatch).
    validation_flags: Mapped[list] = mapped_column(JSONType, default=list, nullable=False)
    raw_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    # Deduplication fingerprint (vendor + number + total).
    fingerprint: Mapped[str | None] = mapped_column(String(64), index=True, nullable=True)

    line_items: Mapped[list[LineItem]] = relationship(
        back_populates="invoice", cascade="all, delete-orphan", order_by="LineItem.position"
    )
    corrections: Mapped[list[Correction]] = relationship(
        back_populates="invoice", cascade="all, delete-orphan"
    )
