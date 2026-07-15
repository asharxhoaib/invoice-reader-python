# invoice-reader-python

[![CI](https://github.com/your-org/invoice-reader-python/actions/workflows/ci.yml/badge.svg)](./.github/workflows/ci.yml)
[![Python](https://img.shields.io/badge/python-3.12-blue.svg)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-async-009688.svg)](https://fastapi.tiangolo.com/)
[![License: MIT](https://img.shields.io/badge/license-MIT-green.svg)](./LICENSE)
[![Ruff](https://img.shields.io/badge/lint-ruff-000000.svg)](https://docs.astral.sh/ruff/)

An AI-powered invoice parsing API. Upload a PDF or image invoice and get back
**structured, validated data** — vendor, invoice number, dates, line items,
subtotal, tax, total, and currency — with per-field confidence scores.

## Features

- **PDF & image ingestion** — PDF, PNG, JPG, TIFF.
- **Digital-first with OCR fallback** — pdfplumber for digital PDFs; Tesseract
  (via pdf2image) for scanned PDFs and images.
- **GPT-4o Vision extraction** — strict JSON schema validated by Pydantic.
- **Cross-check validation** — line items → subtotal → total, ISO 4217 currency,
  date ordering; mismatches flagged and surfaced.
- **Per-field confidence scores** and an overall confidence per invoice.
- **Duplicate detection** — vendor + invoice number + total fingerprint.
- **Vendor templates** that auto-learn from corrections to improve accuracy.
- **Corrections API** with accuracy metrics (correction rate).
- **Batch processing** via Celery workers with job progress + completion webhook.
- **Export** to JSON, CSV, and styled Excel (single or date-range bulk).
- **Immutable audit trail** for every extraction stage.
- Multi-currency, per-key rate limiting, structured JSON logging, health probes.

## Architecture

```mermaid
flowchart LR
    Up[Upload] --> Doc[Document<br/>pdfplumber / Tesseract]
    Doc --> Vis[GPT-4o Vision<br/>structured JSON]
    Vis --> Val[Validate<br/>totals · currency · dates]
    Val --> Conf[Confidence + dedupe]
    Conf --> DB[(PostgreSQL)]
    Conf --> Exp[Export JSON/CSV/XLSX]
```

Full pipeline and component diagrams: [docs/architecture.md](docs/architecture.md).

## Quick start (Docker)

```bash
cp .env.example .env       # add OPENAI_API_KEY
make docker-up             # api + celery-worker + postgres + redis + minio
# API:  http://localhost:8000/api/v1     Docs: http://localhost:8000/docs
```

The image bundles Tesseract and poppler; migrations run on API startup.

## Local development

```bash
make install               # pip install -e ".[dev]"
# system deps for OCR (macOS): brew install tesseract poppler
make samples               # generate sample_invoices/*.pdf
make migrate
make dev                   # API with autoreload
make worker                # Celery worker (separate shell)
make test                  # pytest with coverage
make lint                  # ruff
```

## Sample input / output

Three sample invoices live in [`sample_invoices/`](sample_invoices/) (generated
by `make samples`). Uploading `acme_supplies_INV-1001.pdf` yields:

```json
{
  "vendor_name": "ACME Supplies Inc.",
  "invoice_number": "INV-1001",
  "invoice_date": "2026-01-15",
  "due_date": "2026-02-14",
  "line_items": [
    { "description": "Widget Type A", "quantity": 10, "unit_price": 12.5, "amount": 125.0 },
    { "description": "Widget Type B", "quantity": 5,  "unit_price": 20.0, "amount": 100.0 },
    { "description": "Shipping",      "quantity": 1,  "unit_price": 25.0, "amount": 25.0 }
  ],
  "subtotal": 250.0, "tax_amount": 20.0, "total": 270.0, "currency": "USD",
  "confidence_score": 0.83, "validation_flags": []
}
```

## Extraction accuracy

Accuracy depends on the LLM and document quality. The pipeline improves and
measures it by:

- **Validation gating** — invoices with totals/currency/date inconsistencies are
  marked `needs_review` rather than trusted blindly.
- **Per-field confidence** — fields that pass cross-checks score higher; the
  overall `confidence_score` is their mean.
- **Correction feedback** — `/stats` reports `correction_rate` (fields corrected
  ÷ invoices), and corrections reinforce vendor templates for future accuracy.

## API reference

Full details in [docs/api.md](docs/api.md).

| Method | Endpoint                          | Description                    |
| ------ | --------------------------------- | ------------------------------ |
| POST   | `/api/v1/invoices/upload`         | Upload an invoice              |
| POST   | `/api/v1/invoices/batch`          | Batch upload                   |
| GET    | `/api/v1/invoices`                | List processed invoices        |
| GET    | `/api/v1/invoices/{id}`           | Get extracted data             |
| PUT    | `/api/v1/invoices/{id}/correct`   | Submit corrections             |
| GET    | `/api/v1/invoices/{id}/export`    | Export (json/csv/xlsx)         |
| POST   | `/api/v1/templates`               | Create vendor template         |
| GET    | `/api/v1/stats`                   | Processing statistics          |

### Example

```bash
curl -X POST localhost:8000/api/v1/invoices/upload \
  -H "X-API-Key: $KEY" -F file=@sample_invoices/acme_supplies_INV-1001.pdf
# → 202 {"id": "...", "status": "pending"}

curl localhost:8000/api/v1/invoices/$ID -H "X-API-Key: $KEY"
# → extracted, structured invoice with line items and confidence
```

## Environment variables

See [.env.example](.env.example). Highlights: `DATABASE_URL`, `REDIS_URL`,
`CELERY_*`, `OPENAI_API_KEY`, `VISION_MODEL`, `TESSERACT_CMD`, `OCR_LANGUAGE`,
`PDF_TEXT_MIN_CHARS` (OCR-fallback threshold), `STORAGE_BACKEND` (`local|s3`).

## Project layout

```
src/
  api/         routes, middleware, dependencies
  core/        config, security, exceptions, logging
  services/    ocr, document, vision, validation, extraction,
               template, export, invoice, storage, webhook, dispatch
  models/ schemas/ repositories/ utils/
workers/       celery app + tasks
tests/         unit, integration
alembic/       migrations
sample_invoices/  generator + 3 sample PDFs
docker/        Dockerfile (Tesseract + poppler), docker-compose.yml
```

## License

[MIT](LICENSE)
