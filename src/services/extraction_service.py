"""The extraction pipeline: document -> vision -> validate -> persist -> audit."""

from __future__ import annotations

import asyncio
import uuid

from sqlalchemy import delete
from sqlalchemy.ext.asyncio import AsyncSession

from src.core.logging import get_logger
from src.models.invoice import Invoice, InvoiceStatus
from src.models.line_item import LineItem
from src.repositories.correction_repo import AuditRepository
from src.repositories.invoice_repo import InvoiceRepository
from src.schemas.extraction import ExtractedInvoice
from src.services import validation_service
from src.services.document_service import DocumentService
from src.services.storage import Storage, get_storage
from src.services.template_service import TemplateService
from src.services.vision_service import VisionService

logger = get_logger(__name__)


class ExtractionPipeline:
    def __init__(
        self,
        session: AsyncSession,
        document_service: DocumentService | None = None,
        vision_service: VisionService | None = None,
        storage: Storage | None = None,
    ) -> None:
        self.session = session
        self.documents = document_service or DocumentService()
        self.vision = vision_service or VisionService()
        self.storage = storage or get_storage()
        self.invoices = InvoiceRepository(session)
        self.templates = TemplateService(session)
        self.audit = AuditRepository(session)

    async def process(self, invoice_id: uuid.UUID) -> Invoice:
        invoice = await self.invoices.get(invoice_id)
        if invoice is None:
            raise ValueError(f"Invoice {invoice_id} not found")

        invoice.status = InvoiceStatus.PROCESSING
        await self.session.flush()

        try:
            raw = self.storage.load(invoice.storage_key)
            # Document processing (blocking libs) off the event loop.
            document = await asyncio.to_thread(self.documents.process, raw, invoice.filename)
            invoice.raw_text = document.raw_text
            invoice.source = document.source
            invoice.page_count = document.page_count
            await self.audit.add_entry(
                invoice.id, "document", {"source": document.source, "chars": len(document.raw_text)}
            )

            hint = await self.templates.hint_from_text(invoice.api_key_id, document.raw_text)
            extracted = await self.vision.extract(
                image_b64=document.image_b64,
                media_type=document.image_media_type,
                raw_text=document.raw_text,
                template_hint=hint,
            )
            await self.audit.add_entry(
                invoice.id, "vision_extraction", extracted.model_dump(mode="json")
            )

            result = validation_service.validate(extracted)
            await self._apply(invoice, extracted, result)
            await self.audit.add_entry(
                invoice.id,
                "validation",
                {"flags": result.flags, "confidence": result.field_confidence},
            )

            # Duplicate detection.
            if invoice.fingerprint:
                dup = await self.invoices.find_duplicate(
                    invoice.api_key_id, invoice.fingerprint, exclude_id=invoice.id
                )
                if dup is not None:
                    invoice.status = InvoiceStatus.DUPLICATE
                    invoice.validation_flags = [*invoice.validation_flags, f"duplicate_of:{dup.id}"]

            await self.session.flush()
            return invoice
        except Exception as exc:  # noqa: BLE001
            invoice.status = InvoiceStatus.FAILED
            invoice.error = str(exc)[:2000]
            await self.session.flush()
            logger.exception("Extraction failed for %s", invoice_id)
            raise

    async def _apply(
        self,
        invoice: Invoice,
        extracted: ExtractedInvoice,
        result: validation_service.ValidationResult,
    ) -> None:
        invoice.vendor_name = extracted.vendor_name
        invoice.vendor_address = extracted.vendor_address
        invoice.invoice_number = extracted.invoice_number
        invoice.invoice_date = extracted.invoice_date
        invoice.due_date = extracted.due_date
        invoice.subtotal = extracted.subtotal
        invoice.tax_amount = extracted.tax_amount
        invoice.tax_rate = extracted.tax_rate
        invoice.total = extracted.total
        invoice.currency = extracted.currency
        invoice.payment_terms = extracted.payment_terms
        invoice.notes = extracted.notes
        invoice.confidence_score = result.overall_confidence
        invoice.field_confidence = result.field_confidence
        invoice.validation_flags = result.flags
        invoice.fingerprint = result.fingerprint
        invoice.status = InvoiceStatus.NEEDS_REVIEW if result.flags else InvoiceStatus.EXTRACTED

        # Replace any existing line items (delete by query to avoid async lazy-load).
        await self.session.execute(delete(LineItem).where(LineItem.invoice_id == invoice.id))
        await self.session.flush()
        for position, item in enumerate(extracted.line_items):
            self.session.add(
                LineItem(
                    invoice_id=invoice.id,
                    position=position,
                    description=item.description,
                    quantity=item.quantity,
                    unit_price=item.unit_price,
                    amount=item.amount,
                )
            )
        await self.session.flush()
