"""Small helper to keep secrets (like a user's authenticator key) encrypted in the database.

The key comes from TOTP_ENCRYPTION_KEY (required in production) plus a purpose label, so a key for one use
cannot decrypt another's data. It is separate from JWT_SECRET on purpose: rotating the login-token secret must
not lock everyone out of two-step sign-in, and a leaked JWT secret must not expose authenticator keys.

Secrets written before TOTP_ENCRYPTION_KEY existed were encrypted with a key derived from JWT_SECRET; they still
decrypt (legacy fallback) and are re-encrypted with the new key the next time they are saved.
"""

import base64
import hashlib

from cryptography.fernet import Fernet, InvalidToken

from app.core.config import get_settings


def _fernet(purpose: str, material: str) -> Fernet:
    digest = hashlib.sha256(f"{purpose}:{material}".encode()).digest()
    return Fernet(base64.urlsafe_b64encode(digest))


def _materials() -> list[str]:
    s = get_settings()
    return [m for m in (s.totp_encryption_key, s.jwt_secret) if m]  # current key first, legacy second


def encrypt(purpose: str, text: str) -> str:
    return _fernet(purpose, _materials()[0]).encrypt(text.encode()).decode()


def decrypt(purpose: str, token: str) -> str | None:
    for material in _materials():
        try:
            return _fernet(purpose, material).decrypt(token.encode()).decode()
        except InvalidToken:
            continue
    return None
