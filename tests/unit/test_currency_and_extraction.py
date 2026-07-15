"""Unit tests for currency helpers and vision-response parsing."""

from __future__ import annotations

import pytest

from src.core.exceptions import ExtractionError
from src.services.vision_service import VisionService
from src.utils.currency import is_valid_currency, normalize_currency


def test_is_valid_currency():
    assert is_valid_currency("USD")
    assert is_valid_currency("eur")
    assert not is_valid_currency("XYZ")
    assert not is_valid_currency(None)


def test_normalize_currency_symbols():
    assert normalize_currency("$") == "USD"
    assert normalize_currency("€") == "EUR"
    assert normalize_currency("GBP") == "GBP"
    assert normalize_currency("bogus") is None


def test_parse_valid_json():
    content = (
        '{"vendor_name":"ACME","invoice_number":"INV-9",'
        '"total":100.0,"currency":"usd","line_items":[]}'
    )
    invoice = VisionService.parse(content)
    assert invoice.vendor_name == "ACME"
    assert invoice.currency == "USD"  # normalized to upper by the schema validator


def test_parse_invalid_json_raises():
    with pytest.raises(ExtractionError):
        VisionService.parse("not json")


def test_parse_empty_dates_become_none():
    invoice = VisionService.parse('{"invoice_date":"","due_date":null}')
    assert invoice.invoice_date is None
    assert invoice.due_date is None
