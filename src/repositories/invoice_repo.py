"""Invoice repository."""

from __future__ import annotations

import uuid
from datetime import date, datetime, time

from sqlalchemy import func, select
from sqlalchemy.orm import selectinload

from src.models.invoice import Invoice, InvoiceStatus
from src.repositories.base import BaseRepository


class InvoiceRepository(BaseRepository[Invoice]):
    model = Invoice

    async def get_for_key(
        self, invoice_id: uuid.UUID, api_key_id: uuid.UUID, *, with_items: bool = False
    ) -> Invoice | None:
        stmt = select(Invoice).where(Invoice.id == invoice_id, Invoice.api_key_id == api_key_id)
        if with_items:
            stmt = stmt.options(selectinload(Invoice.line_items))
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def list_for_key(
        self,
        api_key_id: uuid.UUID,
        *,
        status: InvoiceStatus | None = None,
        start_date: date | None = None,
        end_date: date | None = None,
        limit: int = 50,
        offset: int = 0,
        with_items: bool = False,
    ) -> list[Invoice]:
        stmt = select(Invoice).where(Invoice.api_key_id == api_key_id)
        if status is not None:
            stmt = stmt.where(Invoice.status == status)
        if start_date is not None:
            stmt = stmt.where(Invoice.created_at >= datetime.combine(start_date, time.min))
        if end_date is not None:
            stmt = stmt.where(Invoice.created_at <= datetime.combine(end_date, time.max))
        if with_items:
            stmt = stmt.options(selectinload(Invoice.line_items))
        stmt = stmt.order_by(Invoice.created_at.desc()).limit(limit).offset(offset)
        result = await self.session.execute(stmt)
        return list(result.scalars().all())

    async def find_duplicate(
        self, api_key_id: uuid.UUID, fingerprint: str, exclude_id: uuid.UUID | None = None
    ) -> Invoice | None:
        stmt = select(Invoice).where(
            Invoice.api_key_id == api_key_id, Invoice.fingerprint == fingerprint
        )
        if exclude_id is not None:
            stmt = stmt.where(Invoice.id != exclude_id)
        result = await self.session.execute(stmt.limit(1))
        return result.scalar_one_or_none()

    async def status_counts(self, api_key_id: uuid.UUID) -> dict[str, int]:
        result = await self.session.execute(
            select(Invoice.status, func.count(Invoice.id))
            .where(Invoice.api_key_id == api_key_id)
            .group_by(Invoice.status)
        )
        counts = {s.value: 0 for s in InvoiceStatus}
        for status, count in result.all():
            counts[status.value] = count
        return counts

    async def totals(self, api_key_id: uuid.UUID) -> tuple[int, float, float]:
        result = await self.session.execute(
            select(
                func.count(Invoice.id),
                func.coalesce(func.sum(Invoice.total), 0.0),
                func.coalesce(func.avg(Invoice.confidence_score), 0.0),
            ).where(Invoice.api_key_id == api_key_id)
        )
        count, total_amount, avg_conf = result.one()
        return int(count), float(total_amount), float(avg_conf)
