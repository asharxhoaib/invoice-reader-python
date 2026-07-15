"""Deliver signed webhook callbacks on processing completion."""

from __future__ import annotations

import hashlib
import hmac
import json
from typing import Any

import httpx

from src.core.config import settings
from src.core.logging import get_logger

logger = get_logger(__name__)


def _sign(body: bytes) -> str:
    return hmac.new(settings.secret_key.encode("utf-8"), body, hashlib.sha256).hexdigest()


async def deliver(url: str, event: str, payload: dict[str, Any]) -> bool:
    """Best-effort signed POST. Returns True on 2xx, False otherwise."""

    body = json.dumps({"event": event, "data": payload}, default=str).encode("utf-8")
    signature = _sign(body)
    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            response = await client.post(
                url,
                content=body,
                headers={
                    "Content-Type": "application/json",
                    "X-Webhook-Event": event,
                    "X-Webhook-Signature": f"sha256={signature}",
                },
            )
        return response.is_success
    except httpx.HTTPError:
        logger.warning("Webhook delivery failed", extra={"url": url}, exc_info=True)
        return False
