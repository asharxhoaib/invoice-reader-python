"""Unit tests for document processing (real pdfplumber) and security helpers."""

from __future__ import annotations

import pytest

from src.core.exceptions import UnsupportedFileTypeError
from src.core.security import generate_api_key, hash_api_key, verify_api_key
from src.services.document_service import DocumentService, detect_file_type


def test_detect_file_type():
    assert detect_file_type("invoice.pdf") == "pdf"
    assert detect_file_type("scan.PNG") == "image"
    assert detect_file_type("photo.tiff") == "image"


def test_detect_unsupported():
    with pytest.raises(UnsupportedFileTypeError):
        detect_file_type("data.docx")


def test_digital_pdf_text_extraction(sample_bytes):
    data = sample_bytes("acme_supplies_INV-1001.pdf")
    result = DocumentService().process(data, "acme_supplies_INV-1001.pdf")
    assert result.source == "pdf_text"
    assert "ACME Supplies" in result.raw_text
    assert "INV-1001" in result.raw_text
    assert result.page_count == 1


def test_api_key_roundtrip():
    key = generate_api_key()
    assert key.startswith("inv_")
    assert verify_api_key(key, hash_api_key(key))
    assert not verify_api_key("inv_wrong", hash_api_key(key))
