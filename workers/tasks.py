"""Celery tasks for invoice extraction and batch processing."""

from __future__ import annotations

import asyncio
import uuid

from src.core.logging import configure_logging, get_logger
from src.db.session import async_session_factory
from src.models.job import JobStatus, ProcessingJob
from src.services.extraction_service import ExtractionPipeline
from workers.celery_app import celery

logger = get_logger(__name__)


async def _extract(invoice_id: uuid.UUID) -> None:
    async with async_session_factory() as session:
        pipeline = ExtractionPipeline(session)
        await pipeline.process(invoice_id)
        await session.commit()


async def _mark_job(job_id: uuid.UUID, **updates) -> None:
    async with async_session_factory() as session:
        job = await session.get(ProcessingJob, job_id)
        if job is None:
            return
        for key, value in updates.items():
            setattr(job, key, value)
        await session.commit()


async def _notify(job_id: uuid.UUID) -> None:
    """Deliver the completion webhook if the job has one configured."""

    from src.services.webhook_service import deliver

    async with async_session_factory() as session:
        job = await session.get(ProcessingJob, job_id)
        if job is None or not job.webhook_url:
            return
        await deliver(
            job.webhook_url,
            "job.completed",
            {
                "job_id": str(job.id),
                "status": job.status.value,
                "total": job.total,
                "processed": job.processed,
                "failed": job.failed,
            },
        )


@celery.task(name="workers.tasks.extract_invoice", bind=True, max_retries=2)
def extract_invoice_task(self, invoice_id: str, job_id: str) -> dict:
    configure_logging()
    jid = uuid.UUID(job_id)
    try:
        asyncio.run(_mark_job(jid, status=JobStatus.PROCESSING))
        asyncio.run(_extract(uuid.UUID(invoice_id)))
        asyncio.run(_mark_job(jid, status=JobStatus.COMPLETED, processed=1))
        asyncio.run(_notify(jid))
        return {"invoice_id": invoice_id, "status": "completed"}
    except Exception as exc:  # noqa: BLE001
        logger.exception("Extraction task failed for %s", invoice_id)
        asyncio.run(_mark_job(jid, status=JobStatus.FAILED, failed=1, error=str(exc)))
        asyncio.run(_notify(jid))
        raise self.retry(exc=exc, countdown=10) from exc


@celery.task(name="workers.tasks.process_batch", bind=True)
def process_batch_task(self, invoice_ids: list[str], job_id: str) -> dict:
    configure_logging()
    jid = uuid.UUID(job_id)
    asyncio.run(_mark_job(jid, status=JobStatus.PROCESSING))
    processed = 0
    failed = 0
    for invoice_id in invoice_ids:
        try:
            asyncio.run(_extract(uuid.UUID(invoice_id)))
            processed += 1
        except Exception:  # noqa: BLE001 - continue the batch on per-item failure
            logger.exception("Batch item failed: %s", invoice_id)
            failed += 1
        asyncio.run(_mark_job(jid, processed=processed, failed=failed))

    # A batch completes even if some items failed; per-item failures are counted.
    asyncio.run(_mark_job(jid, status=JobStatus.COMPLETED, processed=processed, failed=failed))
    asyncio.run(_notify(jid))
    return {"processed": processed, "failed": failed}
