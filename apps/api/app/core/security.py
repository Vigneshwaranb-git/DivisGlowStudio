import hmac
from datetime import UTC, datetime, timedelta
from typing import Literal

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError

from app.core.config import get_settings

_hasher = PasswordHasher()
TokenKind = Literal["access", "refresh", "mfa", "student"]


def hash_password(password: str) -> str:
    return _hasher.hash(password)


def verify_password(password: str, hashed: str) -> bool:
    try:
        return _hasher.verify(hashed, password)
    except VerifyMismatchError:
        return False


def create_token(subject: str, role: str, kind: TokenKind) -> str:
    s = get_settings()
    if kind == "access":
        delta = timedelta(minutes=s.access_token_minutes)
    elif kind == "student":
        delta = timedelta(days=7)
    elif kind == "mfa":
        delta = timedelta(minutes=5)  # time to type the authenticator code
    else:
        delta = timedelta(days=s.refresh_token_days)
    payload = {"sub": subject, "role": role, "kind": kind, "exp": datetime.now(UTC) + delta}
    return jwt.encode(payload, s.jwt_secret, algorithm=s.jwt_algorithm)


def decode_token(token: str, kind: TokenKind) -> dict:
    s = get_settings()
    payload = jwt.decode(token, s.jwt_secret, algorithms=[s.jwt_algorithm])
    if payload.get("kind") != kind:
        raise jwt.InvalidTokenError("wrong token kind")
    return payload


def constant_time_in(value: str, allowed: set[str]) -> bool:
    return any(hmac.compare_digest(value, a) for a in allowed)
