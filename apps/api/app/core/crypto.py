"""Small helper to keep secrets (like a user's authenticator key) encrypted in the database.

The key is derived from JWT_SECRET and a purpose label, so a key for one use cannot decrypt another's data.
Rotating JWT_SECRET therefore invalidates stored secrets: users re-enrol their authenticator.
"""

import base64
import hashlib

from cryptography.fernet import Fernet, InvalidToken

from app.core.config import get_settings


def _fernet(purpose: str) -> Fernet:
    digest = hashlib.sha256(f"{purpose}:{get_settings().jwt_secret}".encode()).digest()
    return Fernet(base64.urlsafe_b64encode(digest))


def encrypt(purpose: str, text: str) -> str:
    return _fernet(purpose).encrypt(text.encode()).decode()


def decrypt(purpose: str, token: str) -> str | None:
    try:
        return _fernet(purpose).decrypt(token.encode()).decode()
    except InvalidToken:
        return None
