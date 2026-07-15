"""Correction + audit-log repositories."""

from __future__ import annotations

import uuid

from sqlalchemy import func, select

from src.models.audit_log import AuditLog
from src.models.correction import Correction
from src.repositories.base import BaseRepository


class CorrectionRepository(BaseRepository[Correction]):
    model = Correction

    async def count_for_key(self, api_key_id: uuid.UUID) -> int:
        from src.models.invoice import Invoice

        result = await self.session.execute(
            select(func.count(Correction.id))
            .join(Invoice, Invoice.id == Correction.invoice_id)
            .where(Invoice.api_key_id == api_key_id)
        )
        return int(result.scalar() or 0)


class AuditRepository(BaseRepository[AuditLog]):
    model = AuditLog

    async def add_entry(self, invoice_id: uuid.UUID, stage: str, payload: dict) -> AuditLog:
        entry = AuditLog(invoice_id=invoice_id, stage=stage, payload=payload)
        self.session.add(entry)
        await self.session.flush()
        return entry

    async def list_for_invoice(self, invoice_id: uuid.UUID) -> list[AuditLog]:
        result = await self.session.execute(
            select(AuditLog)
            .where(AuditLog.invoice_id == invoice_id)
            .order_by(AuditLog.created_at.asc())
        )
        return list(result.scalars().all())
