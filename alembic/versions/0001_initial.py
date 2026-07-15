"""initial schema

Revision ID: 0001_initial
Revises:
Create Date: 2026-01-01 00:00:00.000000
"""
from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision: str = "0001_initial"
down_revision: str | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def _uuid_pk() -> sa.Column:
    return sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True)


def _timestamps() -> list[sa.Column]:
    return [
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.Column(
            "updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
    ]


def upgrade() -> None:
    op.create_table(
        "api_keys",
        _uuid_pk(),
        sa.Column("name", sa.String(255), nullable=False),
        sa.Column("key_hash", sa.String(128), nullable=False),
        sa.Column("key_prefix", sa.String(32), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("last_used_at", sa.DateTime(timezone=True), nullable=True),
        *_timestamps(),
        sa.UniqueConstraint("key_hash", name="uq_api_keys_key_hash"),
    )
    op.create_index("ix_api_keys_key_hash", "api_keys", ["key_hash"])

    invoice_status = postgresql.ENUM(
        "pending", "processing", "extracted", "needs_review", "corrected", "failed", "duplicate",
        name="invoice_status", create_type=True,
    )
    op.create_table(
        "invoices",
        _uuid_pk(),
        sa.Column("api_key_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("filename", sa.String(512), nullable=False),
        sa.Column("file_type", sa.String(32), nullable=False),
        sa.Column("storage_key", sa.String(1024), nullable=False),
        sa.Column("status", invoice_status, nullable=False, server_default="pending"),
        sa.Column("source", sa.String(32), nullable=False, server_default="vision"),
        sa.Column("page_count", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("error", sa.Text(), nullable=True),
        sa.Column("vendor_name", sa.String(512), nullable=True),
        sa.Column("vendor_address", sa.Text(), nullable=True),
        sa.Column("invoice_number", sa.String(255), nullable=True),
        sa.Column("invoice_date", sa.Date(), nullable=True),
        sa.Column("due_date", sa.Date(), nullable=True),
        sa.Column("subtotal", sa.Float(), nullable=True),
        sa.Column("tax_amount", sa.Float(), nullable=True),
        sa.Column("tax_rate", sa.Float(), nullable=True),
        sa.Column("total", sa.Float(), nullable=True),
        sa.Column("currency", sa.String(3), nullable=True),
        sa.Column("payment_terms", sa.String(255), nullable=True),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("confidence_score", sa.Float(), nullable=False, server_default="0"),
        sa.Column("field_confidence", postgresql.JSONB(), nullable=False, server_default="{}"),
        sa.Column("validation_flags", postgresql.JSONB(), nullable=False, server_default="[]"),
        sa.Column("raw_text", sa.Text(), nullable=True),
        sa.Column("fingerprint", sa.String(64), nullable=True),
        *_timestamps(),
        sa.ForeignKeyConstraint(["api_key_id"], ["api_keys.id"], ondelete="CASCADE"),
    )
    op.create_index("ix_invoices_api_key_id", "invoices", ["api_key_id"])
    op.create_index("ix_invoices_vendor_name", "invoices", ["vendor_name"])
    op.create_index("ix_invoices_invoice_number", "invoices", ["invoice_number"])
    op.create_index("ix_invoices_fingerprint", "invoices", ["fingerprint"])
    op.create_index("ix_invoices_created_at", "invoices", ["created_at"])

    op.create_table(
        "line_items",
        _uuid_pk(),
        sa.Column("invoice_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("position", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("quantity", sa.Float(), nullable=False, server_default="1"),
        sa.Column("unit_price", sa.Float(), nullable=False, server_default="0"),
        sa.Column("amount", sa.Float(), nullable=False, server_default="0"),
        *_timestamps(),
        sa.ForeignKeyConstraint(["invoice_id"], ["invoices.id"], ondelete="CASCADE"),
    )
    op.create_index("ix_line_items_invoice_id", "line_items", ["invoice_id"])

    op.create_table(
        "vendor_templates",
        _uuid_pk(),
        sa.Column("api_key_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("vendor_name", sa.String(512), nullable=False),
        sa.Column("field_positions", postgresql.JSONB(), nullable=False, server_default="{}"),
        sa.Column("sample_count", sa.Integer(), nullable=False, server_default="0"),
        *_timestamps(),
        sa.ForeignKeyConstraint(["api_key_id"], ["api_keys.id"], ondelete="CASCADE"),
    )
    op.create_index("ix_vendor_templates_api_key_id", "vendor_templates", ["api_key_id"])
    op.create_index("ix_vendor_templates_vendor_name", "vendor_templates", ["vendor_name"])

    op.create_table(
        "template_fields",
        _uuid_pk(),
        sa.Column("template_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("field_name", sa.String(128), nullable=False),
        sa.Column("anchor", sa.String(512), nullable=True),
        sa.Column("hint", sa.String(512), nullable=True),
        *_timestamps(),
        sa.ForeignKeyConstraint(["template_id"], ["vendor_templates.id"], ondelete="CASCADE"),
    )
    op.create_index("ix_template_fields_template_id", "template_fields", ["template_id"])

    op.create_table(
        "corrections",
        _uuid_pk(),
        sa.Column("invoice_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("field", sa.String(128), nullable=False),
        sa.Column("original_value", sa.Text(), nullable=True),
        sa.Column("corrected_value", sa.Text(), nullable=True),
        *_timestamps(),
        sa.ForeignKeyConstraint(["invoice_id"], ["invoices.id"], ondelete="CASCADE"),
    )
    op.create_index("ix_corrections_invoice_id", "corrections", ["invoice_id"])

    job_status = postgresql.ENUM(
        "pending", "processing", "completed", "failed", name="job_status", create_type=True
    )
    op.create_table(
        "processing_jobs",
        _uuid_pk(),
        sa.Column("api_key_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("kind", sa.String(32), nullable=False, server_default="single"),
        sa.Column("status", job_status, nullable=False, server_default="pending"),
        sa.Column("total", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("processed", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("failed", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("error", sa.Text(), nullable=True),
        sa.Column("celery_task_id", sa.String(255), nullable=True),
        sa.Column("webhook_url", sa.String(2048), nullable=True),
        *_timestamps(),
    )
    op.create_index("ix_processing_jobs_api_key_id", "processing_jobs", ["api_key_id"])

    op.create_table(
        "audit_logs",
        _uuid_pk(),
        sa.Column("invoice_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("stage", sa.String(64), nullable=False),
        sa.Column("payload", postgresql.JSONB(), nullable=False, server_default="{}"),
        *_timestamps(),
        sa.ForeignKeyConstraint(["invoice_id"], ["invoices.id"], ondelete="CASCADE"),
    )
    op.create_index("ix_audit_logs_invoice_id", "audit_logs", ["invoice_id"])


def downgrade() -> None:
    op.drop_table("audit_logs")
    op.drop_table("processing_jobs")
    op.execute("DROP TYPE IF EXISTS job_status")
    op.drop_table("corrections")
    op.drop_table("template_fields")
    op.drop_table("vendor_templates")
    op.drop_table("line_items")
    op.drop_table("invoices")
    op.execute("DROP TYPE IF EXISTS invoice_status")
    op.drop_table("api_keys")
