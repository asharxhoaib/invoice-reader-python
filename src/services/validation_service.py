"""Validation: cross-check totals, currency, dates; compute confidence + fingerprint."""

from __future__ import annotations

import hashlib
from dataclasses import dataclass, field

from src.schemas.extraction import ExtractedInvoice
from src.utils.currency import is_valid_currency

# Absolute tolerance for money comparisons (covers rounding).
_MONEY_TOLERANCE = 0.02

_CORE_FIELDS = [
    "vendor_name",
    "invoice_number",
    "invoice_date",
    "due_date",
    "subtotal",
    "tax_amount",
    "total",
    "currency",
]


@dataclass
class ValidationResult:
    flags: list[str] = field(default_factory=list)
    field_confidence: dict[str, float] = field(default_factory=dict)
    fingerprint: str | None = None

    @property
    def overall_confidence(self) -> float:
        if not self.field_confidence:
            return 0.0
        return round(sum(self.field_confidence.values()) / len(self.field_confidence), 4)


def _close(a: float | None, b: float | None) -> bool:
    if a is None or b is None:
        return False
    return abs(a - b) <= _MONEY_TOLERANCE


def line_items_total(invoice: ExtractedInvoice) -> float:
    return round(sum(item.amount for item in invoice.line_items), 2)


def validate(invoice: ExtractedInvoice) -> ValidationResult:
    flags: list[str] = []

    line_sum = line_items_total(invoice)
    subtotal_ok = True
    total_ok = True

    if (
        invoice.line_items
        and invoice.subtotal is not None
        and not _close(line_sum, invoice.subtotal)
    ):
        flags.append(f"line_items_sum_mismatch: items={line_sum} subtotal={invoice.subtotal}")
        subtotal_ok = False

    if invoice.subtotal is not None and invoice.total is not None:
        tax = invoice.tax_amount or 0.0
        if not _close(invoice.subtotal + tax, invoice.total):
            flags.append(
                f"total_mismatch: subtotal+tax={round(invoice.subtotal + tax, 2)} "
                f"total={invoice.total}"
            )
            total_ok = False

    if invoice.currency and not is_valid_currency(invoice.currency):
        flags.append(f"invalid_currency: {invoice.currency}")

    if invoice.invoice_date and invoice.due_date and invoice.due_date < invoice.invoice_date:
        flags.append("due_date_before_invoice_date")

    confidence = _confidence(invoice, subtotal_ok, total_ok)
    return ValidationResult(
        flags=flags, field_confidence=confidence, fingerprint=fingerprint(invoice)
    )


def _confidence(invoice: ExtractedInvoice, subtotal_ok: bool, total_ok: bool) -> dict[str, float]:
    scores: dict[str, float] = {}
    for name in _CORE_FIELDS:
        value = getattr(invoice, name, None)
        scores[name] = 0.6 if value not in (None, "") else 0.0

    if invoice.currency and is_valid_currency(invoice.currency):
        scores["currency"] = 0.97
    if subtotal_ok and invoice.subtotal is not None and invoice.line_items:
        scores["subtotal"] = 0.95
    if total_ok and invoice.total is not None:
        scores["total"] = 0.95
        if invoice.tax_amount is not None:
            scores["tax_amount"] = 0.9
    return {k: round(v, 4) for k, v in scores.items()}


def fingerprint(invoice: ExtractedInvoice) -> str | None:
    """Deterministic dedupe key from vendor + invoice number + total."""

    if not (invoice.vendor_name and invoice.invoice_number):
        return None
    total = f"{invoice.total:.2f}" if invoice.total is not None else ""
    raw = f"{invoice.vendor_name.strip().lower()}|{invoice.invoice_number.strip().lower()}|{total}"
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()
