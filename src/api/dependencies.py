"""FastAPI dependencies: authentication and rate limiting."""

from __future__ import annotations

from dataclasses import dataclass

from fastapi import Depends, Request
from sqlalchemy.ext.asyncio import AsyncSession

from src.api.middleware.rate_limit import enforce_rate_limit
from src.core.config import settings
from src.core.exceptions import AuthenticationError
from src.core.security import hash_api_key
from src.db.session import get_session
from src.models.api_key import ApiKey
from src.repositories.api_key_repo import ApiKeyRepository


@dataclass
class AuthContext:
    api_key: ApiKey

    @property
    def api_key_id(self):
        return self.api_key.id


async def get_auth_context(
    request: Request,
    session: AsyncSession = Depends(get_session),
) -> AuthContext:
    raw_key = request.headers.get(settings.api_key_header)
    if not raw_key:
        raise AuthenticationError(f"Missing {settings.api_key_header} header.")
    api_key = await ApiKeyRepository(session).get_by_hash(hash_api_key(raw_key))
    if api_key is None:
        raise AuthenticationError("Invalid API key.")
    await enforce_rate_limit(str(api_key.id))
    return AuthContext(api_key=api_key)
