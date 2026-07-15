"""Redis-backed sliding-window rate limiter (per API key)."""

from __future__ import annotations

import time

from src.core.config import settings
from src.core.exceptions import RateLimitError
from src.utils.redis_client import get_redis

_SLIDING_WINDOW_LUA = """
local key = KEYS[1]
local now = tonumber(ARGV[1])
local window = tonumber(ARGV[2])
local limit = tonumber(ARGV[3])
redis.call('ZREMRANGEBYSCORE', key, 0, now - window)
local count = redis.call('ZCARD', key)
if count >= limit then
    return 0
end
redis.call('ZADD', key, now, tostring(now) .. '-' .. tostring(math.random()))
redis.call('EXPIRE', key, math.ceil(window / 1000))
return 1
"""


async def enforce_rate_limit(identity: str) -> None:
    redis = get_redis()
    now_ms = int(time.time() * 1000)
    window_ms = settings.rate_limit_window_seconds * 1000
    key = f"ratelimit:{identity}"
    allowed = await redis.eval(
        _SLIDING_WINDOW_LUA, 1, key, now_ms, window_ms, settings.rate_limit_requests
    )
    if not allowed:
        raise RateLimitError(
            details={
                "limit": settings.rate_limit_requests,
                "window_seconds": settings.rate_limit_window_seconds,
            }
        )
