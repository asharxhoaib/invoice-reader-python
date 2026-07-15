"""Vendor template matching and learning from corrections."""

from __future__ import annotations

import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.models.invoice import Invoice
from src.models.template import TemplateField, VendorTemplate
from src.repositories.template_repo import TemplateRepository


class TemplateService:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self.repo = TemplateRepository(session)

    async def hint_from_text(self, api_key_id: uuid.UUID, raw_text: str) -> str | None:
        """If a known vendor name appears in the text, return its template hint."""

        if not raw_text:
            return None
        lowered = raw_text.lower()
        for template in await self.repo.list_for_key(api_key_id):
            if template.vendor_name.strip().lower() in lowered:
                return self._render_hint(template)
        return None

    async def hint_for_vendor(self, api_key_id: uuid.UUID, vendor_name: str) -> str | None:
        template = await self.repo.match_vendor(api_key_id, vendor_name)
        return self._render_hint(template) if template else None

    @staticmethod
    def _render_hint(template: VendorTemplate) -> str:
        parts = [f"This invoice is likely from '{template.vendor_name}'."]
        for field in template.fields:
            if field.hint:
                parts.append(f"{field.field_name}: {field.hint}")
        positions = template.field_positions or {}
        if positions:
            parts.append(f"Known field hints: {positions}")
        return " ".join(parts)

    async def learn_from_invoice(
        self, api_key_id: uuid.UUID, invoice: Invoice
    ) -> VendorTemplate | None:
        """Create or reinforce a vendor template from a (corrected) invoice."""

        if not invoice.vendor_name:
            return None
        template = await self.repo.match_vendor(api_key_id, invoice.vendor_name)
        if template is None:
            template = VendorTemplate(
                api_key_id=api_key_id,
                vendor_name=invoice.vendor_name,
                field_positions={"currency": invoice.currency} if invoice.currency else {},
                sample_count=1,
            )
            self.session.add(template)
            await self.session.flush()
        else:
            template.sample_count += 1
            if invoice.currency:
                positions = dict(template.field_positions or {})
                positions["currency"] = invoice.currency
                template.field_positions = positions

        # Record which fields exist as learned anchors (idempotent-ish). Query the
        # names directly to avoid an async lazy-load of the relationship.
        result = await self.session.execute(
            select(TemplateField.field_name).where(TemplateField.template_id == template.id)
        )
        existing = set(result.scalars().all())
        for field_name in ("invoice_number", "total", "currency"):
            value = getattr(invoice, field_name, None)
            if value and field_name not in existing:
                self.session.add(
                    TemplateField(
                        template_id=template.id,
                        field_name=field_name,
                        hint=f"e.g. {value}",
                    )
                )
        await self.session.flush()
        return template
