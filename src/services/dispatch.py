"""Indirection over Celery task enqueueing (easy to stub in tests)."""

from __future__ import annotations

import uuid


def queue_extraction(invoice_id: uuid.UUID, job_id: uuid.UUID) -> str | None:
    from workers.tasks import extract_invoice_task

    return extract_invoice_task.delay(str(invoice_id), str(job_id)).id


def queue_batch(invoice_ids: list[uuid.UUID], job_id: uuid.UUID) -> str | None:
    from workers.tasks import process_batch_task

    return process_batch_task.delay([str(i) for i in invoice_ids], str(job_id)).id
