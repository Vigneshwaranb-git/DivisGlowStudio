"""Agent API keys: random secret shown once, stored only as a SHA-256 hash, limited by scopes."""

import hashlib
import secrets

SCOPES = {
    "catalogue:read": "Read services, prices and classes",
    "availability:read": "Read available dates and time slots",
    "bookings:create": "Create bookings on behalf of a caller",
    "promotions:read": "Read current offers and upcoming class batches",
    "media:write": "Upload generated images/videos as drafts",
}
PREFIX = "dgs_agent_"


def new_key() -> tuple[str, str, str]:
    """(full key, display prefix, hash). The full key is returned to the owner once and never stored."""
    key = PREFIX + secrets.token_urlsafe(32)
    return key, key[: len(PREFIX) + 4], hash_key(key)


def hash_key(key: str) -> str:
    return hashlib.sha256(key.encode()).hexdigest()
