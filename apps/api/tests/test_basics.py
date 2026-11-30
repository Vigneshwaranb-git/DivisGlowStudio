import jwt
import pytest

from app.core.security import create_token, decode_token, hash_password, verify_password


async def test_health(client):
    r = await client.get("/health")
    assert r.status_code == 200
    assert r.json() == {"status": "ok"}
    assert r.headers["x-frame-options"] == "DENY"


async def test_me_requires_auth(client):
    r = await client.get("/api/v1/admin/auth/me")
    assert r.status_code == 401


def test_password_roundtrip():
    h = hash_password("s3cret-pass")
    assert verify_password("s3cret-pass", h)
    assert not verify_password("wrong", h)


def test_token_kinds_not_interchangeable():
    refresh = create_token("abc", "owner", "refresh")
    with pytest.raises(jwt.InvalidTokenError):
        decode_token(refresh, "access")
    assert decode_token(refresh, "refresh")["sub"] == "abc"
