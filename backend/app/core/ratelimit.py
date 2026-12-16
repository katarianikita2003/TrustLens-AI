"""Sliding-window, per-client rate limiter to protect the LLM budget on public endpoints.

In-memory is fine for a single instance; with several replicas, swap for Redis (INCR + EXPIRE).
"""
import time
from collections import defaultdict, deque
from threading import Lock

from fastapi import HTTPException, Request, status

from app.core.config import settings

_hits: dict[str, deque] = defaultdict(deque)
_lock = Lock()


def rate_limit(request: Request) -> None:
    forwarded = request.headers.get("x-forwarded-for")
    client = (forwarded.split(",")[0].strip() if forwarded else None) or (
        request.client.host if request.client else "unknown"
    )
    now = time.monotonic()
    with _lock:
        window = _hits[client]
        while window and now - window[0] > 60:
            window.popleft()
        if len(window) >= settings.RATE_LIMIT_PER_MINUTE:
            raise HTTPException(
                status.HTTP_429_TOO_MANY_REQUESTS,
                f"Rate limit: {settings.RATE_LIMIT_PER_MINUTE} investigations per minute. Try again shortly.",
            )
        window.append(now)


def reset() -> None:
    with _lock:
        _hits.clear()
