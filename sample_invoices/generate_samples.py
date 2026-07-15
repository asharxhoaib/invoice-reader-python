"""Generate the sample invoice PDFs (self-contained minimal PDF writer).

Produces three digital (text-based) invoice PDFs that pdfplumber can extract
text from — no external PDF library required. Run: ``python sample_invoices/generate_samples.py``.
"""

from __future__ import annotations

from pathlib import Path

HERE = Path(__file__).resolve().parent


def _escape(text: str) -> str:
    return text.replace("\\", r"\\").replace("(", r"\(").replace(")", r"\)")


def build_pdf(lines: list[str]) -> bytes:
    """Build a single-page PDF containing ``lines`` using standard Helvetica."""

    # Content stream: one text line per row, top-down.
    parts = ["BT", "/F1 11 Tf", "12 TL", "72 760 Td"]
    for i, line in enumerate(lines):
        if i > 0:
            parts.append("T*")
        parts.append(f"({_escape(line)}) Tj")
    parts.append("ET")
    content = "\n".join(parts).encode("latin-1")

    objects: list[bytes] = []
    objects.append(b"<< /Type /Catalog /Pages 2 0 R >>")
    objects.append(b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>")
    objects.append(
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] "
        b"/Resources << /Font << /F1 5 0 R >> >> /Contents 4 0 R >>"
    )
    objects.append(
        b"<< /Length " + str(len(content)).encode() + b" >>\nstream\n" + content + b"\nendstream"
    )
    objects.append(b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>")

    pdf = bytearray(b"%PDF-1.4\n")
    offsets: list[int] = []
    for i, body in enumerate(objects, start=1):
        offsets.append(len(pdf))
        pdf += f"{i} 0 obj\n".encode() + body + b"\nendobj\n"

    xref_pos = len(pdf)
    pdf += f"xref\n0 {len(objects) + 1}\n".encode()
    pdf += b"0000000000 65535 f \n"
    for off in offsets:
        pdf += f"{off:010d} 00000 n \n".encode()
    pdf += (
        b"trailer\n<< /Size "
        + str(len(objects) + 1).encode()
        + b" /Root 1 0 R >>\nstartxref\n"
        + str(xref_pos).encode()
        + b"\n%%EOF"
    )
    return bytes(pdf)


SAMPLES: dict[str, list[str]] = {
    "acme_supplies_INV-1001.pdf": [
        "ACME Supplies Inc.",
        "123 Industrial Way, Springfield, IL 62701",
        "",
        "INVOICE",
        "Invoice Number: INV-1001",
        "Invoice Date: 2026-01-15",
        "Due Date: 2026-02-14",
        "",
        "Description               Qty    Unit Price    Amount",
        "Widget Type A              10        12.50      125.00",
        "Widget Type B               5        20.00      100.00",
        "Shipping                    1        25.00       25.00",
        "",
        "Subtotal: 250.00",
        "Tax (8%): 20.00",
        "Total: 270.00 USD",
        "Payment Terms: Net 30",
    ],
    "globex_INV-2050.pdf": [
        "Globex Corporation",
        "500 Tech Park, San Jose, CA 95110",
        "",
        "INVOICE  #INV-2050",
        "Date: 2026-03-01",
        "Due: 2026-03-31",
        "",
        "Item                         Quantity   Price     Line Total",
        "Cloud Hosting (monthly)             1   300.00        300.00",
        "Support Plan                        1   150.00        150.00",
        "",
        "Subtotal: 450.00",
        "VAT (10%): 45.00",
        "Total Due: 495.00 EUR",
        "Terms: Due on receipt",
    ],
    "initech_INV-3300.pdf": [
        "Initech LLC",
        "88 Office Plaza, Austin, TX 78701",
        "",
        "Invoice: INV-3300",
        "Invoice Date: 2026-05-20",
        "Due Date: 2026-06-19",
        "",
        "Service                      Hours    Rate      Amount",
        "Consulting                      20    95.00     1900.00",
        "Onboarding                       4    120.00     480.00",
        "",
        "Subtotal: 2380.00",
        "Tax (0%): 0.00",
        "Total: 2380.00 USD",
        "Notes: Thank you for your business.",
    ],
}


def main() -> None:
    for filename, lines in SAMPLES.items():
        (HERE / filename).write_bytes(build_pdf(lines))
        print(f"wrote {filename}")


if __name__ == "__main__":
    main()
