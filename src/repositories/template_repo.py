"""Vendor-template repository."""

from __future__ import annotations

import uuid

from sqlalchemy import func, select
from sqlalchemy.orm import selectinload

from src.models.template import VendorTemplate
from src.repositories.base import BaseRepository


class TemplateRepository(BaseRepository[VendorTemplate]):
    model = VendorTemplate

    async def list_for_key(self, api_key_id: uuid.UUID) -> list[VendorTemplate]:
        result = await self.session.execute(
            select(VendorTemplate)
            .options(selectinload(VendorTemplate.fields))
            .where(VendorTemplate.api_key_id == api_key_id)
            .order_by(VendorTemplate.vendor_name)
        )
        return list(result.scalars().all())

    async def match_vendor(self, api_key_id: uuid.UUID, vendor_name: str) -> VendorTemplate | None:
        """Case-insensitive vendor-name match (exact, then contains)."""

        normalized = vendor_name.strip().lower()
        result = await self.session.execute(
            select(VendorTemplate)
            .options(selectinload(VendorTemplate.fields))
            .where(VendorTemplate.api_key_id == api_key_id)
            .where(func.lower(VendorTemplate.vendor_name) == normalized)
        )
        exact = result.scalar_one_or_none()
        if exact:
            return exact
        result = await self.session.execute(
            select(VendorTemplate)
            .options(selectinload(VendorTemplate.fields))
            .where(VendorTemplate.api_key_id == api_key_id)
            .where(func.lower(VendorTemplate.vendor_name).contains(normalized))
            .limit(1)
        )
        return result.scalar_one_or_none()
