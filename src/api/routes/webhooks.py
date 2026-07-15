"""Webhook utilities: verify a callback endpoint is reachable and signed."""

from __future__ import annotations

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field

from src.api.dependencies import AuthContext, get_auth_context
from src.services.webhook_service import deliver

router = APIRouter(prefix="/webhooks", tags=["webhooks"])


class WebhookTestRequest(BaseModel):
    url: str = Field(pattern=r"^https?://.+")


@router.post("/test")
async def test_webhook(
    payload: WebhookTestRequest,
    auth: AuthContext = Depends(get_auth_context),
) -> dict:
    """Send a signed test event to ``url`` and report whether it was accepted.

    Attach a ``webhook_url`` when uploading to receive a signed ``job.completed``
    callback (header ``X-Webhook-Signature: sha256=<hmac>``) when processing ends.
    """

    ok = await deliver(payload.url, "webhook.test", {"message": "ping"})
    return {"delivered": ok, "url": payload.url}
