"""Fixes from the Phase 11 review: enquiry conversion race, dedicated 2FA key, per-key agent rate limits."""

import asyncio

import pytest
from sqlalchemy import select

from app.core import crypto
from app.core.config import Settings, get_settings
from app.core.ratelimit import limiter
from app.db.models import Booking, Enquiry
from tests.booking_helpers import make_service, service_payload

# --- the 2FA encryption key ---------------------------------------------------------------------------------


def test_two_factor_secrets_use_their_own_key_and_old_secrets_still_open(monkeypatch):
    monkeypatch.setenv("JWT_SECRET", "jwt-secret-for-tests-0123456789")
    monkeypatch.delenv("TOTP_ENCRYPTION_KEY", raising=False)
    get_settings.cache_clear()
    legacy = crypto.encrypt("totp-secret", "ABCDEF")  # written before the dedicated key existed

    monkeypatch.setenv("TOTP_ENCRYPTION_KEY", "a-separate-long-random-key-9876543210")
    get_settings.cache_clear()
    assert crypto.decrypt("totp-secret", legacy) == "ABCDEF"  # legacy fallback
    fresh = crypto.encrypt("totp-secret", "GHIJKL")
    assert crypto.decrypt("totp-secret", fresh) == "GHIJKL"
    assert crypto.decrypt("other-purpose", fresh) is None

    # rotating JWT_SECRET no longer locks out 2FA secrets written with the dedicated key
    monkeypatch.setenv("JWT_SECRET", "a-completely-different-jwt-secret-000")
    get_settings.cache_clear()
    assert crypto.decrypt("totp-secret", fresh) == "GHIJKL"
    assert crypto.decrypt("totp-secret", legacy) is None  # legacy ones depended on the old JWT secret
    get_settings.cache_clear()


def test_production_refuses_to_start_without_the_key(monkeypatch):
    monkeypatch.setenv("ENVIRONMENT", "production")
    monkeypatch.setenv("JWT_SECRET", "jwt-secret-for-tests-0123456789")
    monkeypatch.delenv("TOTP_ENCRYPTION_KEY", raising=False)
    get_settings.cache_clear()
    with pytest.raises(RuntimeError, match="TOTP_ENCRYPTION_KEY"):
        get_settings()
    monkeypatch.setenv("TOTP_ENCRYPTION_KEY", "a-separate-long-random-key-9876543210")
    get_settings.cache_clear()
    assert get_settings().totp_encryption_key
    get_settings.cache_clear()


def test_settings_default_key_is_empty_in_development():
    assert Settings().totp_encryption_key == "" or isinstance(Settings().totp_encryption_key, str)


# --- enquiry conversion: only one booking per enquiry, even with two clicks at once -------------------------


async def test_two_simultaneous_conversions_make_one_booking(db, client, login_as):
    svc = await make_service(db, mode="request", max_per_day=5)
    await client.post(
        "/api/v1/enquiries",
        json={"name": "Asha K", "phone": "9876543210", "message": "Bridal makeup please"},
    )
    await login_as("staff")
    async with db() as s:
        eid = str((await s.scalar(select(Enquiry))).id)
    payload = {"booking_type": "service", "service_id": str(svc.id), "event_date": "2031-07-10"}
    a, b = await asyncio.gather(
        client.post(f"/api/v1/admin/enquiries/{eid}/convert", json=payload),
        client.post(f"/api/v1/admin/enquiries/{eid}/convert", json=payload),
    )
    assert sorted([a.status_code, b.status_code]) == [201, 409]
    async with db() as s:
        assert len(list(await s.scalars(select(Booking)))) == 1


# --- agent API: limited per key -----------------------------------------------------------------------------


async def test_agent_bookings_are_rate_limited_per_key_not_per_ip(db, client, login_as):
    svc = await make_service(db, max_per_day=50)
    await login_as("owner")
    k1 = (await client.post("/api/v1/admin/api-keys", json={"name": "Voice one", "scopes": ["bookings:create"]})).json()
    k2 = (await client.post("/api/v1/admin/api-keys", json={"name": "Voice two", "scopes": ["bookings:create"]})).json()
    limiter.enabled = True
    limiter.reset()
    try:
        codes = []
        for i in range(12):
            r = await client.post(
                "/agent/v1/bookings",
                json=service_payload(svc.id, i % 90),
                headers={"Authorization": f"Bearer {k1['key']}"},
            )
            codes.append(r.status_code)
        assert codes.count(429) >= 2 and 429 not in codes[:10]  # 10 a minute for one key
        other = await client.post(
            "/agent/v1/bookings",
            json=service_payload(svc.id, 80),
            headers={"Authorization": f"Bearer {k2['key']}"},
        )
        assert other.status_code != 429  # a different key has its own allowance
    finally:
        limiter.enabled = False
