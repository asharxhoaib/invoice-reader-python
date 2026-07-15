"""Invoice orchestration: upload, corrections, and statistics."""

from __future__ import annotations

import uuid
from datetime import date, datetime

from sqlalchemy.ext.asyncio import AsyncSession

from src.core.config import settings
from src.core.exceptions import NotFoundError, ValidationError
from src.models.correction import Correction
from src.models.invoice import Invoice, InvoiceStatus
from src.models.job import JobStatus, ProcessingJob
from src.repositories.correction_repo import AuditRepository, CorrectionRepository
from src.repositories.invoice_repo import InvoiceRepository
from src.schemas.invoice import CorrectionRequest
from src.schemas.job import StatsResponse
from src.services import dispatch
from src.services.document_service import detect_file_type
from src.services.storage import get_storage
from src.services.template_service import TemplateService

# Fields a correction may set, with a coercion function.
_FLOAT_FIELDS = {"subtotal", "tax_amount", "tax_rate", "total"}
_DATE_FIELDS = {"invoice_date", "due_date"}
_STR_FIELDS = {
    "vendor_name",
    "vendor_address",
    "invoice_number",
    "currency",
    "payment_terms",
    "notes",
}


class InvoiceService:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self.invoices = InvoiceRepository(session)
        self.corrections = CorrectionRepository(session)
        self.audit = AuditRepository(session)
        self.templates = TemplateService(session)
        self.storage = get_storage()

    async def upload(
        self,
        api_key_id: uuid.UUID,
        filename: str,
        data: bytes,
        webhook_url: str | None = None,
    ) -> tuple[Invoice, ProcessingJob]:
        if len(data) > settings.max_upload_bytes:
            raise ValidationError(
                "File exceeds the maximum upload size.",
                details={"max_bytes": settings.max_upload_bytes},
            )
        file_type = detect_file_type(filename)  # raises on unsupported types

        invoice_id = uuid.uuid4()
        key = f"{api_key_id}/{invoice_id}/{filename}"
        self.storage.save(key, data)

        invoice = await self.invoices.add(
            Invoice(
                id=invoice_id,
                api_key_id=api_key_id,
                filename=filename,
                file_type=file_type,
                storage_key=key,
                status=InvoiceStatus.PENDING,
            )
        )
        job = await self._create_job(api_key_id, kind="single", total=1, webhook_url=webhook_url)
        await self.session.commit()

        task_id = dispatch.queue_extraction(invoice.id, job.id)
        job.celery_task_id = task_id
        await self.session.commit()
        return invoice, job

    async def batch_upload(
        self,
        api_key_id: uuid.UUID,
        files: list[tuple[str, bytes]],
        webhook_url: str | None = None,
    ) -> tuple[ProcessingJob, list[uuid.UUID]]:
        if not files:
            raise ValidationError("No files provided.")
        invoice_ids: list[uuid.UUID] = []
        for filename, data in files:
            file_type = detect_file_type(filename)
            invoice_id = uuid.uuid4()
            key = f"{api_key_id}/{invoice_id}/{filename}"
            self.storage.save(key, data)
            self.session.add(
                Invoice(
                    id=invoice_id,
                    api_key_id=api_key_id,
                    filename=filename,
                    file_type=file_type,
                    storage_key=key,
                    status=InvoiceStatus.PENDING,
                )
            )
            invoice_ids.append(invoice_id)

        job = await self._create_job(
            api_key_id, kind="batch", total=len(invoice_ids), webhook_url=webhook_url
        )
        await self.session.commit()

        task_id = dispatch.queue_batch(invoice_ids, job.id)
        job.celery_task_id = task_id
        await self.session.commit()
        return job, invoice_ids

    async def _create_job(
        self, api_key_id: uuid.UUID, kind: str, total: int, webhook_url: str | None = None
    ) -> ProcessingJob:
        job = ProcessingJob(
            api_key_id=api_key_id,
            kind=kind,
            status=JobStatus.PENDING,
            total=total,
            webhook_url=webhook_url,
        )
        self.session.add(job)
        await self.session.flush()
        return job

    async def correct(self, invoice: Invoice, request: CorrectionRequest) -> Invoice:
        for item in request.corrections:
            field = item.field
            original = getattr(invoice, field, None) if _is_known(field) else None
            self.session.add(
                Correction(
                    invoice_id=invoice.id,
                    field=field,
                    original_value=None if original is None else str(original),
                    corrected_value=item.corrected_value,
                )
            )
            _apply_correction(invoice, field, item.corrected_value)

        invoice.status = InvoiceStatus.CORRECTED
        await self.session.flush()
        await self.audit.add_entry(
            invoice.id,
            "correction",
            {"fields": [c.field for c in request.corrections]},
        )
        # Reinforce the vendor template from the corrected data.
        await self.templates.learn_from_invoice(invoice.api_key_id, invoice)
        await self.session.flush()
        return invoice

    async def get_owned(
        self, invoice_id: uuid.UUID, api_key_id: uuid.UUID, *, with_items: bool = False
    ) -> Invoice:
        invoice = await self.invoices.get_for_key(invoice_id, api_key_id, with_items=with_items)
        if invoice is None:
            raise NotFoundError("Invoice not found.")
        return invoice

    async def stats(self, api_key_id: uuid.UUID) -> StatsResponse:
        count, total_amount, avg_conf = await self.invoices.totals(api_key_id)
        by_status = await self.invoices.status_counts(api_key_id)
        corrected = await self.corrections.count_for_key(api_key_id)
        rate = round(corrected / count, 4) if count else 0.0
        return StatsResponse(
            total_invoices=count,
            by_status=by_status,
            total_extracted_amount=round(total_amount, 2),
            average_confidence=round(avg_conf, 4),
            fields_corrected=corrected,
            correction_rate=rate,
        )


def _is_known(field: str) -> bool:
    return field in _FLOAT_FIELDS or field in _DATE_FIELDS or field in _STR_FIELDS


def _apply_correction(invoice: Invoice, field: str, value: str | None) -> None:
    if field in _STR_FIELDS:
        setattr(invoice, field, value)
    elif field in _FLOAT_FIELDS:
        setattr(invoice, field, _to_float(value))
    elif field in _DATE_FIELDS:
        setattr(invoice, field, _to_date(value))
    else:
        raise ValidationError(f"Unknown or non-correctable field: {field}")


def _to_float(value: str | None) -> float | None:
    if value in (None, ""):
        return None
    try:
        return float(str(value).replace(",", ""))
    except ValueError as exc:
        raise ValidationError(f"Invalid number: {value}") from exc


def _to_date(value: str | None) -> date | None:
    if value in (None, ""):
        return None
    try:
        return datetime.strptime(str(value), "%Y-%m-%d").date()
    except ValueError as exc:
        raise ValidationError(f"Invalid date (expected YYYY-MM-DD): {value}") from exc
