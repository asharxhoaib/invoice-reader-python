"""API-key generation, hashing, and verification."""

from __future__ import annotations

import hashlib
import hmac
import secrets

from src.core.config import settings

_API_KEY_PREFIX = "inv_"


def generate_api_key() -> str:
    return f"{_API_KEY_PREFIX}{secrets.token_urlsafe(32)}"


def hash_api_key(raw_key: str) -> str:
    return hmac.new(
        settings.secret_key.encode("utf-8"), raw_key.encode("utf-8"), hashlib.sha256
    ).hexdigest()


def verify_api_key(raw_key: str, stored_hash: str) -> bool:
    return hmac.compare_digest(hash_api_key(raw_key), stored_hash)
