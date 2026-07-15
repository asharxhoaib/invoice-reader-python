"""Unit tests for export formatting (JSON, CSV, Excel)."""

from __future__ import annotations

import csv
import io
import json
import uuid
from datetime import date

from src.models.invoice import Invoice, InvoiceStatus
from src.models.line_item import LineItem
from src.services.export_service import export_invoices


def _invoice() -> Invoice:
    inv = Invoice(
        id=uuid.uuid4(),
        api_key_id=uuid.uuid4(),
        filename="a.pdf",
        file_type="pdf",
        storage_key="k",
        status=InvoiceStatus.EXTRACTED,
        vendor_name="ACME",
        invoice_number="INV-1",
        invoice_date=date(2026, 1, 1),
        subtotal=100.0,
        tax_amount=10.0,
        total=110.0,
        currency="USD",
        confidence_score=0.9,
    )
    inv.line_items = [
        LineItem(position=0, description="Widget", quantity=2, unit_price=50.0, amount=100.0)
    ]
    return inv


def test_export_json():
    result = export_invoices([_invoice()], "json")
    assert result.media_type == "application/json"
    data = json.loads(result.data)
    assert data[0]["vendor_name"] == "ACME"
    assert data[0]["line_items"][0]["description"] == "Widget"


def test_export_csv():
    result = export_invoices([_invoice()], "csv")
    assert result.media_type == "text/csv"
    rows = list(csv.reader(io.StringIO(result.data.decode())))
    assert rows[0][0] == "invoice_id"
    assert "ACME" in rows[1]
    assert "Widget" in rows[1]


def test_export_xlsx_is_valid_workbook():
    result = export_invoices([_invoice()], "xlsx")
    assert result.filename == "invoices.xlsx"
    # Valid xlsx files are zip archives starting with 'PK'.
    assert result.data[:2] == b"PK"


def test_export_unknown_format_raises():
    import pytest

    from src.core.exceptions import ValidationError

    with pytest.raises(ValidationError):
        export_invoices([_invoice()], "pdf")
