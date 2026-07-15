"""Vendor template + template field models."""

from __future__ import annotations

import uuid
from typing import TYPE_CHECKING

from sqlalchemy import ForeignKey, Integer, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from src.db.base import Base, TimestampMixin, UUIDMixin
from src.models._json import JSONType

if TYPE_CHECKING:
    pass


class VendorTemplate(UUIDMixin, TimestampMixin, Base):
    __tablename__ = "vendor_templates"

    api_key_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("api_keys.id", ondelete="CASCADE"), index=True, nullable=False
    )
    vendor_name: Mapped[str] = mapped_column(String(512), index=True, nullable=False)
    # Free-form hints (currency, expected fields, keywords) improving extraction.
    field_positions: Mapped[dict] = mapped_column(JSONType, default=dict, nullable=False)
    # How many corrected invoices contributed to this template.
    sample_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    fields: Mapped[list[TemplateField]] = relationship(
        back_populates="template", cascade="all, delete-orphan"
    )


class TemplateField(UUIDMixin, TimestampMixin, Base):
    __tablename__ = "template_fields"

    template_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("vendor_templates.id", ondelete="CASCADE"), index=True, nullable=False
    )
    field_name: Mapped[str] = mapped_column(String(128), nullable=False)
    # A regex / keyword anchor learned from corrections for this field.
    anchor: Mapped[str | None] = mapped_column(String(512), nullable=True)
    hint: Mapped[str | None] = mapped_column(String(512), nullable=True)

    template: Mapped[VendorTemplate] = relationship(back_populates="fields")
