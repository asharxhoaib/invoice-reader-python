"""Invoice endpoints: upload, batch, list, detail, correct, export, jobs, stats."""

from __future__ import annotations

import uuid
from datetime import date

from fastapi import APIRouter, Depends, File, Form, Query, UploadFile, status
from sqlalchemy.ext.asyncio import AsyncSession
from starlette.responses import Response

from src.api.dependencies import AuthContext, get_auth_context
from src.core.exceptions import NotFoundError
from src.db.session import get_session
from src.models.invoice import InvoiceStatus
from src.repositories.invoice_repo import InvoiceRepository
from src.repositories.job_repo import JobRepository
from src.schemas.invoice import (
    CorrectionRequest,
    InvoiceDetail,
    InvoiceResponse,
    InvoiceUploadResponse,
    LineItemResponse,
)
from src.schemas.job import BatchUploadResponse, JobResponse, StatsResponse
from src.services.export_service import export_invoices
from src.services.invoice_service import InvoiceService

router = APIRouter(tags=["invoices"])


@router.post(
    "/invoices/upload",
    response_model=InvoiceUploadResponse,
    status_code=status.HTTP_202_ACCEPTED,
)
async def upload_invoice(
    file: UploadFile = File(...),
    webhook_url: str | None = Form(None),
    auth: AuthContext = Depends(get_auth_context),
    session: AsyncSession = Depends(get_session),
) -> InvoiceUploadResponse:
    data = await file.read()
    invoice, _ = await InvoiceService(session).upload(
        auth.api_key_id, file.filename or "upload", data, webhook_url
    )
    return InvoiceUploadResponse.model_validate(invoice)


@router.post(
    "/invoices/batch", response_model=BatchUploadResponse, status_code=status.HTTP_202_ACCEPTED
)
async def batch_upload(
    files: list[UploadFile] = File(...),
    webhook_url: str | None = Form(None),
    auth: AuthContext = Depends(get_auth_context),
    session: AsyncSession = Depends(get_session),
) -> BatchUploadResponse:
    payload = [(f.filename or "upload", await f.read()) for f in files]
    job, invoice_ids = await InvoiceService(session).batch_upload(
        auth.api_key_id, payload, webhook_url
    )
    return BatchUploadResponse(job_id=job.id, invoice_ids=invoice_ids, total=job.total)


@router.get("/invoices", response_model=list[InvoiceResponse])
async def list_invoices(
    status_filter: InvoiceStatus | None = Query(None, alias="status"),
    start_date: date | None = Query(None),
    end_date: date | None = Query(None),
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    auth: AuthContext = Depends(get_auth_context),
    session: AsyncSession = Depends(get_session),
) -> list[InvoiceResponse]:
    invoices = await InvoiceRepository(session).list_for_key(
        auth.api_key_id,
        status=status_filter,
        start_date=start_date,
        end_date=end_date,
        limit=limit,
        offset=offset,
    )
    return [InvoiceResponse.model_validate(i) for i in invoices]


@router.get("/invoices/jobs/{job_id}", response_model=JobResponse)
async def get_job(
    job_id: uuid.UUID,
    auth: AuthContext = Depends(get_auth_context),
    session: AsyncSession = Depends(get_session),
) -> JobResponse:
    job = await JobRepository(session).get(job_id)
    if job is None or job.api_key_id != auth.api_key_id:
        raise NotFoundError("Job not found.")
    return JobResponse.model_validate(job)


@router.get("/invoices/export")
async def export_range(
    format: str = Query("json"),
    start_date: date | None = Query(None),
    end_date: date | None = Query(None),
    auth: AuthContext = Depends(get_auth_context),
    session: AsyncSession = Depends(get_session),
) -> Response:
    invoices = await InvoiceRepository(session).list_for_key(
        auth.api_key_id,
        start_date=start_date,
        end_date=end_date,
        limit=1000,
        with_items=True,
    )
    result = export_invoices(invoices, format)
    return Response(
        content=result.data,
        media_type=result.media_type,
        headers={"Content-Disposition": f'attachment; filename="{result.filename}"'},
    )


@router.get("/invoices/{invoice_id}", response_model=InvoiceDetail)
async def get_invoice(
    invoice_id: uuid.UUID,
    auth: AuthContext = Depends(get_auth_context),
    session: AsyncSession = Depends(get_session),
) -> InvoiceDetail:
    invoice = await InvoiceService(session).get_owned(invoice_id, auth.api_key_id, with_items=True)
    detail = InvoiceDetail.model_validate(invoice)
    detail.line_items = [LineItemResponse.model_validate(li) for li in invoice.line_items]
    return detail


@router.put("/invoices/{invoice_id}/correct", response_model=InvoiceDetail)
async def correct_invoice(
    invoice_id: uuid.UUID,
    payload: CorrectionRequest,
    auth: AuthContext = Depends(get_auth_context),
    session: AsyncSession = Depends(get_session),
) -> InvoiceDetail:
    service = InvoiceService(session)
    invoice = await service.get_owned(invoice_id, auth.api_key_id, with_items=True)
    invoice = await service.correct(invoice, payload)
    # Reload column attributes (e.g. server-updated updated_at) before serializing.
    await session.refresh(invoice, ["line_items"])
    await session.refresh(invoice)
    detail = InvoiceDetail.model_validate(invoice)
    detail.line_items = [LineItemResponse.model_validate(li) for li in invoice.line_items]
    return detail


@router.get("/invoices/{invoice_id}/export")
async def export_invoice(
    invoice_id: uuid.UUID,
    format: str = Query("json"),
    auth: AuthContext = Depends(get_auth_context),
    session: AsyncSession = Depends(get_session),
) -> Response:
    invoice = await InvoiceService(session).get_owned(invoice_id, auth.api_key_id, with_items=True)
    result = export_invoices([invoice], format)
    return Response(
        content=result.data,
        media_type=result.media_type,
        headers={"Content-Disposition": f'attachment; filename="{result.filename}"'},
    )


@router.get("/stats", response_model=StatsResponse)
async def stats(
    auth: AuthContext = Depends(get_auth_context),
    session: AsyncSession = Depends(get_session),
) -> StatsResponse:
    return await InvoiceService(session).stats(auth.api_key_id)
