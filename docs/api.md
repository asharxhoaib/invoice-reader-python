# API Reference

Base URL: `http://localhost:8000/api/v1`

All endpoints except `/health*` require `X-API-Key`. Errors are structured JSON:
`{ "error": { "code": ..., "message": ..., "details": {} } }`. Every response
carries `X-Correlation-ID`.

## Authentication

```
X-API-Key: inv_<token>
```

Keys scope invoices, templates, and jobs. Requests are rate limited per key.

## Health

| Method | Path            | Description                         |
| ------ | --------------- | ----------------------------------- |
| GET    | `/health`       | Liveness                            |
| GET    | `/health/ready` | Readiness (Postgres + Redis)        |

## Invoices

| Method | Path                                   | Description                          |
| ------ | -------------------------------------- | ------------------------------------ |
| POST   | `/invoices/upload`                     | Upload one invoice (PDF/PNG/JPG/TIFF)|
| POST   | `/invoices/batch`                      | Upload multiple invoices             |
| GET    | `/invoices`                            | List (filter by status, date range)  |
| GET    | `/invoices/{id}`                       | Get extracted data + line items      |
| PUT    | `/invoices/{id}/correct`               | Submit field corrections             |
| GET    | `/invoices/{id}/export?format=`        | Export one (json/csv/xlsx)           |
| GET    | `/invoices/export?format=&start_date=&end_date=` | Bulk range export          |
| GET    | `/invoices/jobs/{job_id}`              | Processing job status                |

### Upload (multipart/form-data)
Fields: `file` (required), `webhook_url` (optional). Returns `202 Accepted` with
the invoice id and `pending` status; extraction runs asynchronously.

```json
{ "id": "uuid", "filename": "acme.pdf", "status": "pending" }
```

### Get invoice
```json
{
  "id": "uuid",
  "status": "extracted",
  "source": "pdf_text",
  "vendor_name": "ACME Supplies Inc.",
  "invoice_number": "INV-1001",
  "invoice_date": "2026-01-15",
  "due_date": "2026-02-14",
  "subtotal": 250.0, "tax_amount": 20.0, "total": 270.0, "currency": "USD",
  "confidence_score": 0.83,
  "field_confidence": { "total": 0.95, "currency": 0.97, "...": "..." },
  "validation_flags": [],
  "line_items": [
    { "position": 0, "description": "Widget Type A", "quantity": 10, "unit_price": 12.5, "amount": 125.0 }
  ]
}
```

Statuses: `pending → processing → extracted | needs_review | failed | duplicate`,
and `corrected` after a correction.

### Corrections
```json
PUT /invoices/{id}/correct
{ "corrections": [ { "field": "vendor_name", "corrected_value": "ACME Supplies LLC" } ] }
```
Correctable fields: vendor_name, vendor_address, invoice_number, currency,
payment_terms, notes (strings); subtotal, tax_amount, tax_rate, total (numbers);
invoice_date, due_date (YYYY-MM-DD). Corrections are stored and reinforce the
vendor template.

## Templates

| Method | Path          | Description                    |
| ------ | ------------- | ------------------------------ |
| POST   | `/templates`  | Create a vendor template       |
| GET    | `/templates`  | List vendor templates          |

## Webhooks

| Method | Path              | Description                            |
| ------ | ----------------- | -------------------------------------- |
| POST   | `/webhooks/test`  | Send a signed test event to a URL      |

Attach `webhook_url` when uploading to receive a signed `job.completed` callback
(`X-Webhook-Signature: sha256=<hmac>`) when processing finishes.

## Stats

| Method | Path       | Description                                 |
| ------ | ---------- | ------------------------------------------- |
| GET    | `/stats`   | Totals, status breakdown, correction rate   |

```json
{
  "total_invoices": 12,
  "by_status": { "extracted": 9, "needs_review": 2, "duplicate": 1 },
  "total_extracted_amount": 15230.55,
  "average_confidence": 0.86,
  "fields_corrected": 4,
  "correction_rate": 0.33
}
```
