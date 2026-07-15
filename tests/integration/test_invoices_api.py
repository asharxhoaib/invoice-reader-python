"""Integration tests for the invoice pipeline and API."""

from __future__ import annotations


def _h(seeded):
    return {"X-API-Key": seeded["raw_key"]}


async def test_health(client):
    assert (await client.get("/api/v1/health")).status_code == 200


async def test_auth_required(client, seeded):
    assert (await client.get("/api/v1/invoices")).status_code == 401
    ok = await client.get("/api/v1/invoices", headers=_h(seeded))
    assert ok.status_code == 200


async def test_upload_accepts_and_queues(client, seeded, sample_bytes):
    data = sample_bytes("acme_supplies_INV-1001.pdf")
    resp = await client.post(
        "/api/v1/invoices/upload",
        files={"file": ("acme.pdf", data, "application/pdf")},
        headers=_h(seeded),
    )
    assert resp.status_code == 202
    assert resp.json()["status"] == "pending"


async def test_upload_unsupported_type(client, seeded):
    resp = await client.post(
        "/api/v1/invoices/upload",
        files={"file": ("note.docx", b"junk", "application/octet-stream")},
        headers=_h(seeded),
    )
    assert resp.status_code == 415


async def test_full_pipeline_extracts_fields(client, seeded, sample_bytes, process_invoice):
    invoice_id = await process_invoice(
        "acme_supplies_INV-1001.pdf", sample_bytes("acme_supplies_INV-1001.pdf")
    )
    resp = await client.get(f"/api/v1/invoices/{invoice_id}", headers=_h(seeded))
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "extracted"
    assert body["vendor_name"] == "ACME Supplies Inc."
    assert body["invoice_number"] == "INV-1001"
    assert body["total"] == 270.0
    assert body["currency"] == "USD"
    assert len(body["line_items"]) == 3
    assert body["validation_flags"] == []
    assert body["confidence_score"] > 0.6
    assert body["source"] == "pdf_text"


async def test_list_and_filter(client, seeded, sample_bytes, process_invoice):
    await process_invoice("globex_INV-2050.pdf", sample_bytes("globex_INV-2050.pdf"))
    listing = await client.get("/api/v1/invoices", headers=_h(seeded))
    assert listing.status_code == 200
    assert len(listing.json()) == 1
    filtered = await client.get("/api/v1/invoices?status=extracted", headers=_h(seeded))
    assert len(filtered.json()) == 1


async def test_duplicate_detection(client, seeded, sample_bytes, process_invoice):
    data = sample_bytes("acme_supplies_INV-1001.pdf")
    await process_invoice("acme.pdf", data)
    second_id = await process_invoice("acme_copy.pdf", data)
    resp = await client.get(f"/api/v1/invoices/{second_id}", headers=_h(seeded))
    assert resp.json()["status"] == "duplicate"
    assert any("duplicate_of" in f for f in resp.json()["validation_flags"])


async def test_stats(client, seeded, sample_bytes, process_invoice):
    await process_invoice("acme.pdf", sample_bytes("acme_supplies_INV-1001.pdf"))
    stats = await client.get("/api/v1/stats", headers=_h(seeded))
    assert stats.status_code == 200
    body = stats.json()
    assert body["total_invoices"] == 1
    assert body["total_extracted_amount"] == 270.0
    assert body["average_confidence"] > 0
