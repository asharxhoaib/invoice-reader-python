"""GPT-4o Vision structured field extraction."""

from __future__ import annotations

import json

from src.core.config import settings
from src.core.exceptions import ExtractionError
from src.core.logging import get_logger
from src.schemas.extraction import ExtractedInvoice

logger = get_logger(__name__)

_SYSTEM_PROMPT = """You are an expert invoice data-extraction engine.
Extract the fields below from the invoice and respond with a SINGLE JSON object.
Use null for anything not present. Dates must be ISO 8601 (YYYY-MM-DD). Numbers
must be plain decimals (no currency symbols or thousands separators). Currency
must be a 3-letter ISO 4217 code.

JSON shape:
{
  "vendor_name": string|null,
  "vendor_address": string|null,
  "invoice_number": string|null,
  "invoice_date": "YYYY-MM-DD"|null,
  "due_date": "YYYY-MM-DD"|null,
  "line_items": [{"description": str, "quantity": num, "unit_price": num, "amount": num}],
  "subtotal": number|null,
  "tax_amount": number|null,
  "tax_rate": number|null,
  "total": number|null,
  "currency": string|null,
  "payment_terms": string|null,
  "notes": string|null
}
Return ONLY the JSON object."""


class VisionService:
    def __init__(self, api_key: str | None = None, model: str | None = None) -> None:
        self.api_key = api_key if api_key is not None else settings.openai_api_key
        self.model = model or settings.vision_model
        self._client = None

    def _get_client(self):
        if self._client is None:
            if not self.api_key:
                raise ExtractionError("OPENAI_API_KEY is not configured.")
            from openai import AsyncOpenAI

            self._client = AsyncOpenAI(api_key=self.api_key)
        return self._client

    def _build_user_content(
        self,
        image_b64: str | None,
        media_type: str | None,
        raw_text: str,
        template_hint: str | None,
    ) -> list[dict]:
        instructions = "Extract the invoice fields as specified."
        if template_hint:
            instructions += f"\n\nVendor hint: {template_hint}"
        if raw_text:
            instructions += f"\n\nOCR/extracted text for reference:\n{raw_text[:6000]}"

        content: list[dict] = [{"type": "text", "text": instructions}]
        if image_b64 and media_type:
            content.append(
                {
                    "type": "image_url",
                    "image_url": {"url": f"data:{media_type};base64,{image_b64}"},
                }
            )
        return content

    async def extract(
        self,
        *,
        image_b64: str | None,
        media_type: str | None,
        raw_text: str,
        template_hint: str | None = None,
    ) -> ExtractedInvoice:
        client = self._get_client()
        try:
            response = await client.chat.completions.create(
                model=self.model,
                messages=[
                    {"role": "system", "content": _SYSTEM_PROMPT},
                    {
                        "role": "user",
                        "content": self._build_user_content(
                            image_b64, media_type, raw_text, template_hint
                        ),
                    },
                ],
                temperature=0.0,
                max_tokens=settings.vision_max_tokens,
                response_format={"type": "json_object"},
            )
            content = response.choices[0].message.content or "{}"
        except Exception as exc:  # noqa: BLE001
            logger.exception("Vision extraction failed")
            raise ExtractionError(f"Vision extraction failed: {exc}") from exc

        return self.parse(content)

    @staticmethod
    def parse(content: str) -> ExtractedInvoice:
        """Parse and validate the model's JSON into :class:`ExtractedInvoice`."""

        try:
            data = json.loads(content)
        except json.JSONDecodeError as exc:
            raise ExtractionError("The model did not return valid JSON.") from exc
        try:
            return ExtractedInvoice.model_validate(data)
        except Exception as exc:  # noqa: BLE001 - pydantic ValidationError
            raise ExtractionError(f"Extraction did not match schema: {exc}") from exc
