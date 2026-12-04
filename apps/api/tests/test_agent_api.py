"""Agent API (/agent/v1): scoped keys, hashed at rest, booking with source=voice, draft media."""

import io
import uuid

import pytest
from PIL import Image
from sqlalchemy import select

from app.db.models import ApiKey, Booking
from app.main import app
from app.routers.deps import current_user
from app.services import agent_keys
from app.services.storage import get_storage
from tests.booking_helpers import make_batch, make_service, open_slots, service_payload
from tests.fakes import FakeStorage

K = "/api/v1/admin/api-keys"
A = "/agent/v1"


async def mint(client, login_as, scopes, name="Voice agent"):
    if current_user not in app.dependency_overrides:
        await login_as("owner")
    r = await client.post(K, json={"name": name, "scopes": scopes})
    assert r.status_code == 201, r.text
    return r.json()


def auth(key):
    return {"Authorization": f"Bearer {key}"}


def test_key_format_and_hash():
    key, prefix, digest = agent_keys.new_key()
    assert key.startswith("dgs_agent_") and key.startswith(prefix) and len(digest) == 64
    assert digest == agent_keys.hash_key(key) and key not in digest


async def test_only_the_owner_manages_keys_and_the_secret_is_shown_once(db, client, login_as):
    assert (await client.get(K)).status_code == 401
    await login_as("staff")
    assert (await client.post(K, json={"name": "x y", "scopes": ["catalogue:read"]})).status_code == 403
    await login_as("owner")
    created = await mint(client, login_as, ["catalogue:read"])
    assert created["key"].startswith("dgs_agent_")
    listed = (await client.get(K)).json()
    assert "key" not in listed[0] and listed[0]["key_prefix"] == created["key_prefix"]
    async with db() as s:  # stored hashed, never the secret
        row = (await s.scalars(select(ApiKey))).one()
        assert row.key_hash != created["key"] and created["key"] not in row.key_hash
    bad = await client.post(K, json={"name": "bad scope", "scopes": ["nope"]})
    assert bad.status_code == 422


async def test_requests_need_a_valid_key_with_the_right_scope(db, client, login_as):
    created = await mint(client, login_as, ["catalogue:read"])
    client.cookies.clear()
    assert (await client.get(f"{A}/catalogue")).status_code == 401
    assert (await client.get(f"{A}/catalogue", headers=auth("dgs_agent_wrong"))).status_code == 401
    ok = await client.get(f"{A}/catalogue", headers=auth(created["key"]))
    assert ok.status_code == 200 and ok.json()["prices_in"] == "paise"
    assert (await client.get(f"{A}/catalogue", headers={"X-API-Key": created["key"]})).status_code == 200
    assert (await client.get(f"{A}/promotions", headers=auth(created["key"]))).status_code == 403
    assert (await client.get(K)).json()[0]["last_used_at"] is not None


async def test_a_revoked_key_stops_working(db, client, login_as):
    created = await mint(client, login_as, ["catalogue:read"])
    assert (await client.post(f"{K}/{created['id']}/revoke")).json()["is_active"] is False
    client.cookies.clear()
    assert (await client.get(f"{A}/catalogue", headers=auth(created["key"]))).status_code == 401


async def test_catalogue_availability_and_booking_with_voice_source(db, client, login_as):
    svc = await make_service(db)
    await open_slots(db)
    created = await mint(
        client, login_as, ["catalogue:read", "availability:read", "bookings:create", "promotions:read"]
    )
    client.cookies.clear()
    h = auth(created["key"])
    cat = (await client.get(f"{A}/catalogue", headers=h)).json()
    assert cat["services"][0]["id"] == str(svc.id) and cat["services"][0]["price_paise"] == 1_000_000

    month = (await client.get(f"{A}/availability", params={"service_id": str(svc.id), "month": "2099-01"}, headers=h))
    assert month.status_code == 200 and "days" in month.json()

    r = await client.post(f"{A}/bookings", json=service_payload(svc.id), headers=h)
    assert r.status_code == 201, r.text
    out = r.json()
    assert out["payment_url"].endswith(f"/booking/{out['ref_code']}")
    async with db() as s:
        b = (await s.scalars(select(Booking))).one()
        assert b.source == "voice"

    again = await client.post(f"{A}/bookings", json=service_payload(svc.id, 1), headers=h)
    assert again.status_code in (409, 422)  # same day, max_per_day=1: no double booking via the agent either
    nopol = await client.post(f"{A}/bookings", json={**service_payload(svc.id, 2), "accept_policies": False}, headers=h)
    assert nopol.status_code == 422

    promo = (await client.get(f"{A}/promotions", headers=h)).json()
    assert set(promo) == {"offers", "featured_services", "upcoming_batches"}


async def test_promotions_list_upcoming_batches(db, client, login_as):
    await make_batch(db, capacity=3)
    created = await mint(client, login_as, ["promotions:read"])
    client.cookies.clear()
    promo = (await client.get(f"{A}/promotions", headers=auth(created["key"]))).json()
    assert promo["upcoming_batches"] and promo["upcoming_batches"][0]["seats_left"] == 3


@pytest.fixture
def storage():
    fake = FakeStorage()
    app.dependency_overrides[get_storage] = lambda: fake
    yield fake
    app.dependency_overrides.pop(get_storage, None)


async def test_agent_upload_becomes_a_draft_until_the_owner_approves(db, client, login_as, storage):
    full = await mint(client, login_as, ["media:write"], name="Video agent")
    h = auth(full["key"])
    key = f"uploads/{uuid.uuid4()}.jpg"
    buf = io.BytesIO()
    Image.new("RGB", (1600, 900), (180, 90, 120)).save(buf, format="JPEG")
    storage.objects[key] = buf.getvalue()
    r = await client.post(f"{A}/media/complete", json={"key": key, "alt_text": "Reel cover"}, headers=h)
    assert r.status_code == 201 and r.json()["status"] == "draft"
    ok = await client.post(f"/api/v1/admin/media/{r.json()['id']}/approve")
    assert ok.json()["status"] == "published"


async def test_agent_media_needs_its_scope_and_validates_the_type(db, client, login_as, storage):
    created = await mint(client, login_as, ["catalogue:read"])
    full = await mint(client, login_as, ["media:write"], name="Video agent")
    r = await client.post(f"{A}/media/presign", json={"content_type": "image/png", "size": 10}, headers=auth(created["key"]))
    assert r.status_code == 403
    bad = await client.post(f"{A}/media/presign", json={"content_type": "text/html", "size": 10}, headers=auth(full["key"]))
    assert bad.status_code == 415
    badkey = await client.post(f"{A}/media/complete", json={"key": "../etc/passwd"}, headers=auth(full["key"]))
    assert badkey.status_code == 422
