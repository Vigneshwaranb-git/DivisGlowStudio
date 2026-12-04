import hashlib

from slowapi import Limiter
from slowapi.util import get_remote_address
from starlette.requests import Request

limiter = Limiter(key_func=get_remote_address, default_limits=["120/minute"])


def agent_key_func(request: Request) -> str:
    """Rate-limit agent calls per key, not per IP, so a leaked key cannot flood the calendar."""
    raw = request.headers.get("x-api-key") or request.headers.get("authorization") or ""
    if raw:
        return "agent:" + hashlib.sha256(raw.encode()).hexdigest()[:16]
    return get_remote_address(request)
