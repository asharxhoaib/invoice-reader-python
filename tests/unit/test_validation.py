"""Unit tests for extraction validation, confidence, and fingerprinting."""

from __future__ import annotations

from datetime import date

from src.schemas.extraction import ExtractedInvoice, ExtractedLineItem
from src.services import validation_service


def _invoice(**kwargs) -> ExtractedInvoice:
    base = {
        "vendor_name": "ACME",
        "invoice_number": "INV-1",
        "line_items": [
            ExtractedLineItem(description="a", quantity=1, unit_price=100.0, amount=100.0)
        ],
        "subtotal": 100.0,
        "tax_amount": 10.0,
        "total": 110.0,
        "currency": "USD",
    }
    base.update(kwargs)
    return ExtractedInvoice(**base)


def test_valid_invoice_has_no_flags():
    result = validation_service.validate(_invoice())
    assert result.flags == []
    assert result.overall_confidence > 0.6


def test_line_items_sum_mismatch_flagged():
    inv = _invoice(subtotal=999.0)
    result = validation_service.validate(inv)
    assert any("line_items_sum_mismatch" in f for f in result.flags)


def test_total_mismatch_flagged():
    inv = _invoice(total=500.0)
    result = validation_service.validate(inv)
    assert any("total_mismatch" in f for f in result.flags)


def test_invalid_currency_flagged():
    inv = _invoice(currency="XYZ")
    result = validation_service.validate(inv)
    assert any("invalid_currency" in f for f in result.flags)


def test_due_before_invoice_flagged():
    inv = _invoice(invoice_date=date(2026, 5, 1), due_date=date(2026, 4, 1))
    result = validation_service.validate(inv)
    assert "due_date_before_invoice_date" in result.flags


def test_fingerprint_stable_and_distinct():
    a = validation_service.fingerprint(_invoice())
    b = validation_service.fingerprint(_invoice())
    c = validation_service.fingerprint(_invoice(invoice_number="INV-2"))
    assert a == b
    assert a != c


def test_fingerprint_none_without_key_fields():
    assert validation_service.fingerprint(_invoice(vendor_name=None)) is None


def test_confidence_currency_high_when_valid():
    result = validation_service.validate(_invoice())
    assert result.field_confidence["currency"] > 0.9
    assert result.field_confidence["total"] > 0.9
