"""Shared fixtures: in-memory DB, fake Redis, local storage, deterministic vision.

The OCR binary, OpenAI Vision, and Celery are replaced with in-process fakes so
the suite is hermetic. pdfplumber runs for real against the generated samples.
"""

from __future__ import annotations

import uuid
from collections.abc import AsyncIterator
from datetime import date
from pathlib import Path

import pytest
from fakeredis import aioredis as fake_aioredis
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.pool import StaticPool

import src.utils.redis_client as redis_client
from src.core.config import settings
from src.core.security import generate_api_key, hash_api_key
from src.db.base import Base
from src.db.session import get_session
from src.main import app
from src.models import ApiKey
from src.schemas.extraction import ExtractedInvoice, ExtractedLineItem

SAMPLES_DIR = Path(__file__).resolve().parent.parent / "sample_invoices"

# Canned structured data keyed by the invoice number present in the OCR text.
_CANNED = {
    "INV-1001": ExtractedInvoice(
        vendor_name="ACME Supplies Inc.",
        vendor_address="123 Industrial Way, Springfield, IL 62701",
        invoice_number="INV-1001",
        invoice_date=date(2026, 1, 15),
        due_date=date(2026, 2, 14),
        line_items=[
            ExtractedLineItem(
                description="Widget Type A", quantity=10, unit_price=12.5, amount=125.0
            ),
            ExtractedLineItem(
                description="Widget Type B", quantity=5, unit_price=20.0, amount=100.0
            ),
            ExtractedLineItem(description="Shipping", quantity=1, unit_price=25.0, amount=25.0),
        ],
        subtotal=250.0,
        tax_amount=20.0,
        tax_rate=8.0,
        total=270.0,
        currency="USD",
        payment_terms="Net 30",
    ),
    "INV-2050": ExtractedInvoice(
        vendor_name="Globex Corporation",
        invoice_number="INV-2050",
        invoice_date=date(2026, 3, 1),
        due_date=date(2026, 3, 31),
        line_items=[
            ExtractedLineItem(
                description="Cloud Hosting", quantity=1, unit_price=300.0, amount=300.0
            ),
            ExtractedLineItem(
                description="Support Plan", quantity=1, unit_price=150.0, amount=150.0
            ),
        ],
        subtotal=450.0,
        tax_amount=45.0,
        total=495.0,
        currency="EUR",
    ),
}

_DEFAULT = ExtractedInvoice(
    vendor_name="Unknown Vendor",
    invoice_number="INV-0000",
    subtotal=100.0,
    tax_amount=0.0,
    total=100.0,
    currency="USD",
    line_items=[ExtractedLineItem(description="Item", quantity=1, unit_price=100.0, amount=100.0)],
)


def _canned_for(raw_text: str) -> ExtractedInvoice:
    for number, invoice in _CANNED.items():
        if number in (raw_text or ""):
            return invoice.model_copy(deep=True)
    return _DEFAULT.model_copy(deep=True)


@pytest.fixture(autouse=True)
def fake_redis(monkeypatch: pytest.MonkeyPatch):
    client = fake_aioredis.FakeRedis(decode_responses=True)
    monkeypatch.setattr(redis_client, "_client", client)
    monkeypatch.setattr("src.api.dependencies.enforce_rate_limit", _noop_rate_limit)
    return client


async def _noop_rate_limit(identity: str) -> None:
    return None


@pytest.fixture(autouse=True)
def fake_externals(monkeypatch: pytest.MonkeyPatch, tmp_path):
    import src.services.storage as storage_module

    monkeypatch.setattr(settings, "storage_backend", "local")
    monkeypatch.setattr(settings, "storage_dir", str(tmp_path / "storage"))
    storage_module.reset_storage()

    async def _fake_extract(self, *, image_b64, media_type, raw_text, template_hint=None):
        return _canned_for(raw_text)

    monkeypatch.setattr("src.services.vision_service.VisionService.extract", _fake_extract)

    # Never enqueue real Celery work.
    monkeypatch.setattr("src.services.dispatch.queue_extraction", lambda i, j: "task")
    monkeypatch.setattr("src.services.dispatch.queue_batch", lambda ids, j: "task")
    yield
    storage_module.reset_storage()


@pytest.fixture
async def engine():
    eng = create_async_engine(
        "sqlite+aiosqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    async with eng.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    yield eng
    await eng.dispose()


@pytest.fixture
async def session_factory(engine):
    return async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)


@pytest.fixture
async def db_session(session_factory) -> AsyncIterator[AsyncSession]:
    async with session_factory() as session:
        yield session
        await session.commit()


@pytest.fixture
async def seeded(session_factory):
    raw_key = generate_api_key()
    async with session_factory() as session:
        api_key = ApiKey(name="default", key_hash=hash_api_key(raw_key), key_prefix=raw_key[:12])
        session.add(api_key)
        await session.commit()
        return {"raw_key": raw_key, "api_key_id": api_key.id}


@pytest.fixture
async def client(session_factory) -> AsyncIterator[AsyncClient]:
    async def _override_get_session() -> AsyncIterator[AsyncSession]:
        async with session_factory() as session:
            try:
                yield session
                await session.commit()
            except Exception:
                await session.rollback()
                raise

    app.dependency_overrides[get_session] = _override_get_session
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac
    app.dependency_overrides.clear()


@pytest.fixture
def sample_bytes():
    def _read(name: str) -> bytes:
        return (SAMPLES_DIR / name).read_bytes()

    return _read


@pytest.fixture
def process_invoice(session_factory, seeded):
    """Upload a file and run the extraction pipeline synchronously; return the id."""

    from src.services.extraction_service import ExtractionPipeline
    from src.services.invoice_service import InvoiceService

    async def _run(filename: str, data: bytes) -> uuid.UUID:
        async with session_factory() as session:
            invoice, _ = await InvoiceService(session).upload(seeded["api_key_id"], filename, data)
            await session.commit()
            invoice_id = invoice.id
        async with session_factory() as session:
            await ExtractionPipeline(session).process(invoice_id)
            await session.commit()
        return invoice_id

    return _run
