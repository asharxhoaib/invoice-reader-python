"""Export invoices to JSON, CSV, or Excel."""

from __future__ import annotations

import csv
import io
import json
from dataclasses import dataclass

from src.core.exceptions import ValidationError
from src.models.invoice import Invoice

_FORMATS = {"json", "csv", "xlsx"}

_HEADERS = [
    "invoice_id",
    "vendor_name",
    "invoice_number",
    "invoice_date",
    "due_date",
    "currency",
    "subtotal",
    "tax_amount",
    "total",
    "status",
    "confidence_score",
    "line_description",
    "line_quantity",
    "line_unit_price",
    "line_amount",
]


@dataclass
class ExportResult:
    data: bytes
    media_type: str
    filename: str


def _invoice_dict(invoice: Invoice) -> dict:
    return {
        "id": str(invoice.id),
        "vendor_name": invoice.vendor_name,
        "vendor_address": invoice.vendor_address,
        "invoice_number": invoice.invoice_number,
        "invoice_date": invoice.invoice_date.isoformat() if invoice.invoice_date else None,
        "due_date": invoice.due_date.isoformat() if invoice.due_date else None,
        "currency": invoice.currency,
        "subtotal": invoice.subtotal,
        "tax_amount": invoice.tax_amount,
        "tax_rate": invoice.tax_rate,
        "total": invoice.total,
        "status": invoice.status.value,
        "confidence_score": invoice.confidence_score,
        "payment_terms": invoice.payment_terms,
        "notes": invoice.notes,
        "line_items": [
            {
                "description": li.description,
                "quantity": li.quantity,
                "unit_price": li.unit_price,
                "amount": li.amount,
            }
            for li in invoice.line_items
        ],
    }


def _flatten_rows(invoice: Invoice) -> list[list]:
    base = [
        str(invoice.id),
        invoice.vendor_name,
        invoice.invoice_number,
        invoice.invoice_date.isoformat() if invoice.invoice_date else None,
        invoice.due_date.isoformat() if invoice.due_date else None,
        invoice.currency,
        invoice.subtotal,
        invoice.tax_amount,
        invoice.total,
        invoice.status.value,
        invoice.confidence_score,
    ]
    if not invoice.line_items:
        return [base + [None, None, None, None]]
    return [
        base + [li.description, li.quantity, li.unit_price, li.amount] for li in invoice.line_items
    ]


def export_invoices(invoices: list[Invoice], fmt: str) -> ExportResult:
    fmt = fmt.lower()
    if fmt not in _FORMATS:
        raise ValidationError(
            f"Unsupported export format: {fmt}", details={"supported": sorted(_FORMATS)}
        )
    if fmt == "json":
        return _to_json(invoices)
    if fmt == "csv":
        return _to_csv(invoices)
    return _to_xlsx(invoices)


def _to_json(invoices: list[Invoice]) -> ExportResult:
    payload = [_invoice_dict(inv) for inv in invoices]
    data = json.dumps(payload, indent=2, default=str).encode("utf-8")
    return ExportResult(data, "application/json", "invoices.json")


def _to_csv(invoices: list[Invoice]) -> ExportResult:
    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow(_HEADERS)
    for invoice in invoices:
        for row in _flatten_rows(invoice):
            writer.writerow(["" if v is None else v for v in row])
    return ExportResult(buffer.getvalue().encode("utf-8"), "text/csv", "invoices.csv")


def _to_xlsx(invoices: list[Invoice]) -> ExportResult:
    try:
        from openpyxl import Workbook
        from openpyxl.styles import Font, PatternFill
    except ImportError as exc:  # pragma: no cover
        raise ValidationError("openpyxl is not installed for Excel export.") from exc

    wb = Workbook()
    ws = wb.active
    ws.title = "Invoices"

    header_font = Font(bold=True, color="FFFFFF")
    header_fill = PatternFill("solid", fgColor="2F5496")
    ws.append(_HEADERS)
    for cell in ws[1]:
        cell.font = header_font
        cell.fill = header_fill

    grand_total = 0.0
    for invoice in invoices:
        for row in _flatten_rows(invoice):
            ws.append(row)
        grand_total += invoice.total or 0.0

    ws.append([])
    total_row = ["" for _ in _HEADERS]
    total_row[0] = "GRAND TOTAL"
    total_row[8] = round(grand_total, 2)
    ws.append(total_row)
    ws[ws.max_row][0].font = Font(bold=True)
    ws[ws.max_row][8].font = Font(bold=True)

    for column_cells in ws.columns:
        width = max((len(str(c.value)) for c in column_cells if c.value is not None), default=10)
        ws.column_dimensions[column_cells[0].column_letter].width = min(width + 2, 40)

    buffer = io.BytesIO()
    wb.save(buffer)
    return ExportResult(
        buffer.getvalue(),
        "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        "invoices.xlsx",
    )
