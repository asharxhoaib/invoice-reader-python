# Architecture

`invoice-reader-python` is a clean, layered system: API → Service → Repository,
with an asynchronous extraction pipeline at its core.

```
┌──────────────────────────────────────────────────────────────┐
│                       API Layer (FastAPI)                      │
│  routes/ (invoices, templates, webhooks)  dependencies.py      │
│  middleware/ (correlation, rate_limit)                         │
└───────────────┬───────────────────────────────┬───────────────┘
                │                               │
      ┌─────────▼──────────┐        ┌───────────▼──────────┐
      │  Service Layer      │        │  Domain Layer         │
      │  invoice_service    │        │  models/ schemas/     │
      │  extraction_service │        │  exceptions           │
      │  document / ocr     │        └───────────────────────┘
      │  vision / validation│
      │  template / export  │        ┌───────────────────────┐
      │  webhook / storage  │───────▶│  Celery workers        │
      └─────────┬──────────┘        │  (batch + async jobs)  │
                │                    └───────────────────────┘
      ┌─────────▼─────────┐   ┌───────────┐   ┌──────────────┐
      │ Repository Layer   │   │  Redis    │   │  Storage      │
      │ (SQLAlchemy async) │   │ (limits + │   │  local / S3   │
      └─────────┬─────────┘   │  broker)  │   │  (MinIO)      │
                │             └───────────┘   └──────────────┘
          ┌─────▼─────┐
          │ PostgreSQL│
          └───────────┘
```

## Extraction pipeline

```mermaid
flowchart TD
    U[Upload PDF/image] --> S[Store original file]
    S --> Q[Queue Celery job]
    Q --> D{File type}
    D -- PDF --> P[pdfplumber text]
    P --> Sparse{Text sparse?}
    Sparse -- no --> V
    Sparse -- yes --> O1[pdf2image + Tesseract OCR]
    D -- image --> O2[Tesseract OCR]
    O1 --> V
    O2 --> V
    P --> Render[Render page image]
    V[GPT-4o Vision extraction] --> Val[Validation<br/>totals, currency, dates]
    Render --> V
    T[(Vendor templates)] -. hint .-> V
    Val --> Conf[Per-field confidence]
    Conf --> Dup{Duplicate?<br/>vendor+number+total}
    Dup -- yes --> MarkDup[status = duplicate]
    Dup -- no --> Done[status = extracted / needs_review]
    Done --> Audit[(Immutable audit log)]
    Done --> WH[Webhook on completion]
```

## Key design decisions

- **Digital-first, OCR fallback** — PDFs are read with pdfplumber; only when the
  extracted text is sparse (a scanned PDF) does the pipeline rasterize with
  pdf2image and OCR with Tesseract. Images go straight to OCR. Both paths also
  render a page image for the vision model.
- **Structured extraction** — GPT-4o Vision is prompted for a strict JSON shape,
  which is parsed and validated by a Pydantic `ExtractedInvoice` model before it
  ever touches the database.
- **Cross-check validation** — line-item amounts must sum to the subtotal, and
  subtotal + tax must equal the total; currency is validated against ISO 4217 and
  dates for ordering. Failures become `validation_flags` and set the invoice to
  `needs_review`. Per-field confidence rewards fields that pass these checks.
- **Deduplication** — a `vendor + invoice_number + total` fingerprint flags
  duplicates on ingest.
- **Templates that learn** — corrected invoices reinforce a per-vendor template;
  a matching vendor's hints are fed back into future extractions.
- **Auditability** — every stage (document, vision, validation, correction) is
  appended to an immutable audit log.
- **Background & batch** — single and ZIP/multi-file uploads are processed by
  Celery workers with tracked job progress and an optional completion webhook.
- **Export** — JSON (raw), CSV (flattened, one row per line item), and styled
  Excel (openpyxl) — single invoice or date-range bulk.
