"""Integration tests for corrections, export, templates, and batch."""

from __future__ import annotations

import csv
import io


def _h(seeded):
    return {"X-API-Key": seeded["raw_key"]}


async def test_correction_updates_and_learns_template(
    client, seeded, sample_bytes, process_invoice
):
    invoice_id = await process_invoice("acme.pdf", sample_bytes("acme_supplies_INV-1001.pdf"))
    resp = await client.put(
        f"/api/v1/invoices/{invoice_id}/correct",
        json={"corrections": [{"field": "vendor_name", "corrected_value": "ACME Supplies LLC"}]},
        headers=_h(seeded),
    )
    assert resp.status_code == 200
    assert resp.json()["status"] == "corrected"
    assert resp.json()["vendor_name"] == "ACME Supplies LLC"

    # A vendor template should have been learned from the correction.
    templates = await client.get("/api/v1/templates", headers=_h(seeded))
    assert any(t["vendor_name"] == "ACME Supplies LLC" for t in templates.json())


async def test_correction_invalid_number_rejected(client, seeded, sample_bytes, process_invoice):
    invoice_id = await process_invoice("acme.pdf", sample_bytes("acme_supplies_INV-1001.pdf"))
    resp = await client.put(
        f"/api/v1/invoices/{invoice_id}/correct",
        json={"corrections": [{"field": "total", "corrected_value": "not-a-number"}]},
        headers=_h(seeded),
    )
    assert resp.status_code == 422


async def test_export_json_csv_xlsx(client, seeded, sample_bytes, process_invoice):
    invoice_id = await process_invoice("acme.pdf", sample_bytes("acme_supplies_INV-1001.pdf"))

    js = await client.get(f"/api/v1/invoices/{invoice_id}/export?format=json", headers=_h(seeded))
    assert js.status_code == 200
    assert js.json()[0]["invoice_number"] == "INV-1001"

    cs = await client.get(f"/api/v1/invoices/{invoice_id}/export?format=csv", headers=_h(seeded))
    rows = list(csv.reader(io.StringIO(cs.text)))
    assert rows[0][0] == "invoice_id"
    assert len(rows) == 4  # header + 3 line items

    xl = await client.get(f"/api/v1/invoices/{invoice_id}/export?format=xlsx", headers=_h(seeded))
    assert xl.content[:2] == b"PK"


async def test_bulk_export_range(client, seeded, sample_bytes, process_invoice):
    await process_invoice("acme.pdf", sample_bytes("acme_supplies_INV-1001.pdf"))
    resp = await client.get("/api/v1/invoices/export?format=json", headers=_h(seeded))
    assert resp.status_code == 200
    assert len(resp.json()) == 1


async def test_create_and_list_template(client, seeded):
    created = await client.post(
        "/api/v1/templates",
        json={
            "vendor_name": "Globex Corporation",
            "field_positions": {"currency": "EUR"},
            "fields": [{"field_name": "invoice_number", "hint": "top-right, INV-####"}],
        },
        headers=_h(seeded),
    )
    assert created.status_code == 201
    assert created.json()["fields"][0]["field_name"] == "invoice_number"

    listed = await client.get("/api/v1/templates", headers=_h(seeded))
    assert any(t["vendor_name"] == "Globex Corporation" for t in listed.json())


async def test_batch_upload(client, seeded, sample_bytes):
    files = [
        ("files", ("a.pdf", sample_bytes("acme_supplies_INV-1001.pdf"), "application/pdf")),
        ("files", ("b.pdf", sample_bytes("globex_INV-2050.pdf"), "application/pdf")),
    ]
    resp = await client.post("/api/v1/invoices/batch", files=files, headers=_h(seeded))
    assert resp.status_code == 202
    body = resp.json()
    assert body["total"] == 2
    assert len(body["invoice_ids"]) == 2

    job = await client.get(f"/api/v1/invoices/jobs/{body['job_id']}", headers=_h(seeded))
    assert job.status_code == 200
    assert job.json()["kind"] == "batch"
