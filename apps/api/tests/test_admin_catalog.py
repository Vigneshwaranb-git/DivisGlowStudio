from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import select

from app.db.models import AuditLog, Media, Service, ServiceCategory
from tests.booking_helpers import customer, make_batch, make_service, service_payload

A = "/api/v1/admin"


async def category(db) -> str:
    async with db() as s:
        c = ServiceCategory(name="Bridal", slug="bridal")
        s.add(c)
        await s.commit()
        return str(c.id)


def svc(cat, **over):
    return {"category_id": cat, "name": "Classic Bride", "slug": "classic-bride",
            "base_price_paise": 2_500_000, "booking_mode": "request", **over}


# --- access control ------------------------------------------------------------------------------


async def test_catalog_requires_login_and_owner_role(db, client, login_as):
    for path in ("/services", "/classes", "/service-categories"):
        assert (await client.get(f"{A}{path}")).status_code == 401
    await login_as("staff")
    for path in ("/services", "/classes", "/service-categories"):
        assert (await client.get(f"{A}{path}")).status_code == 403, path
    assert (await client.post(f"{A}/services", json={})).status_code == 403


# --- services ------------------------------------------------------------------------------------


async def test_service_lifecycle_updates_the_public_site_and_audits(db, client, login_as, spy):
    owner = await login_as("owner")
    cat = await category(db)
    r = await client.post(f"{A}/services", json=svc(cat, inclusions=["HD makeup", "Hairstyling"]))
    assert r.status_code == 201, r.text
    sid = r.json()["id"]
    assert spy == [("services",)]

    public = (await client.get("/api/v1/services")).json()
    assert [(s["slug"], s["base_price_paise"]) for s in public] == [("classic-bride", 2_500_000)]
    assert public[0]["inclusions"] == ["HD makeup", "Hairstyling"]

    up = await client.patch(f"{A}/services/{sid}", json={"base_price_paise": 3_000_000, "is_featured": True})
    assert up.status_code == 200 and up.json()["base_price_paise"] == 3_000_000 and up.json()["name"] == "Classic Bride"
    assert (await client.get("/api/v1/services/classic-bride")).json()["base_price_paise"] == 3_000_000

    await client.patch(f"{A}/services/{sid}", json={"is_active": False})
    assert (await client.get("/api/v1/services")).json() == []  # hidden from the public site
    assert len(spy) == 3
    async with db() as s:
        logs = list(await s.scalars(select(AuditLog.action).where(AuditLog.user_id == owner.id)))
    assert logs.count("service.update") == 2 and "service.create" in logs


@pytest.mark.parametrize(
    "bad",
    [{"slug": "Has Spaces"}, {"slug": "UPPER"}, {"base_price_paise": -1}, {"advance_percent": 0},
     {"advance_percent": 101}, {"booking_mode": "auto"}, {"name": "x"}, {"max_per_day": 0},
     {"category_id": "3f2b1c9e-0000-4000-8000-000000000000"}, {"cover_media_id": "3f2b1c9e-0000-4000-8000-000000000000"}],
)
async def test_service_validation(db, client, login_as, bad):
    await login_as("owner")
    cat = await category(db)
    assert (await client.post(f"{A}/services", json=svc(cat, **bad))).status_code == 422


async def test_duplicate_slug_is_409_and_price_can_be_on_enquiry(db, client, login_as):
    await login_as("owner")
    cat = await category(db)
    assert (await client.post(f"{A}/services", json=svc(cat, base_price_paise=None))).status_code == 201
    assert (await client.post(f"{A}/services", json=svc(cat))).status_code == 409
    assert (await client.get("/api/v1/services")).json()[0]["base_price_paise"] is None


async def test_cover_image_must_exist_and_is_exposed(db, client, login_as):
    await login_as("owner")
    cat = await category(db)
    async with db() as s:
        m = Media(kind="image", storage_key="k", url="https://cdn.test/cover.webp")
        s.add(m)
        await s.commit()
        mid = str(m.id)
    assert (await client.post(f"{A}/services", json=svc(cat, cover_media_id=mid))).status_code == 201
    assert (await client.get("/api/v1/services")).json()[0]["cover_url"] == "https://cdn.test/cover.webp"


async def test_service_with_bookings_cannot_be_deleted_but_unused_can(db, client, login_as):
    await login_as("owner")
    used = await make_service(db, slug="used")
    assert (await client.post("/api/v1/bookings", json=service_payload(used.id, 1))).status_code == 201
    r = await client.delete(f"{A}/services/{used.id}")
    assert r.status_code == 409 and "Deactivate" in r.json()["detail"]
    cat = await category(db)
    sid = (await client.post(f"{A}/services", json=svc(cat, slug="unused"))).json()["id"]
    assert (await client.delete(f"{A}/services/{sid}")).status_code == 204
    assert (await client.delete(f"{A}/services/{sid}")).status_code == 404


async def test_addon_crud_and_protection_when_used(db, client, login_as):
    await login_as("owner")
    s = await make_service(db, max_per_day=3)
    a = (await client.post(f"{A}/services/{s.id}/addons", json={"name": "Extra person", "price_paise": 250_000})).json()
    assert (await client.get("/api/v1/services")).json()[0]["addons"][0]["price_paise"] == 250_000
    changed = await client.patch(f"{A}/addons/{a['id']}", json={"name": "Extra person", "price_paise": 300_000})
    assert changed.json()["price_paise"] == 300_000
    assert (await client.post(f"{A}/services/{s.id}/addons", json={"name": "x", "price_paise": -5})).status_code == 422

    booked = await client.post("/api/v1/bookings", json=service_payload(s.id, 1, addon_ids=[a["id"]]))
    assert booked.json()["subtotal_paise"] == 1_000_000 + 300_000
    assert (await client.delete(f"{A}/addons/{a['id']}")).status_code == 409  # used: deactivate instead
    other = (await client.post(f"{A}/services/{s.id}/addons", json={"name": "Unused", "price_paise": 1})).json()
    assert (await client.delete(f"{A}/addons/{other['id']}")).status_code == 204


# --- classes and batches -------------------------------------------------------------------------


def klass(**over):
    return {"name": "Saree Pleating", "slug": "saree-pleating", "fee_paise": 250_000,
            "syllabus": ["Pleating basics", "Draping"], "gives_certificate": True, **over}


def later(days=20):
    start = datetime.now(UTC) + timedelta(days=days)
    return {"starts_at": start.isoformat(), "ends_at": (start + timedelta(hours=6)).isoformat(), "capacity": 5}


async def test_class_and_batch_lifecycle_shows_on_public_site(db, client, login_as, spy):
    await login_as("owner")
    cid = (await client.post(f"{A}/classes", json=klass())).json()["id"]
    assert (await client.post(f"{A}/classes", json=klass())).status_code == 409
    b = await client.post(f"{A}/classes/{cid}/batches", json={**later(), "venue": "Studio", "fee_paise_override": 200_000})
    assert b.status_code == 201 and b.json()["seats_taken"] == 0
    pub = (await client.get("/api/v1/classes/saree-pleating")).json()
    assert pub["syllabus"] == ["Pleating basics", "Draping"]
    assert (pub["batches"][0]["fee_paise"], pub["batches"][0]["seats_left"]) == (200_000, 5)
    assert ("classes",) in spy


@pytest.mark.parametrize(
    "bad",
    [{"starts_at": "2020-01-01T10:00:00+05:30", "ends_at": "2020-01-01T16:00:00+05:30"},
     {"ends_at": "2020-01-01T10:00:00+00:00"}, {"capacity": 0}, {"starts_at": "2030-01-01T10:00:00"}],
    ids=["past", "ends-before-start", "zero-capacity", "naive-time"],
)
async def test_batch_validation(db, client, login_as, bad):
    await login_as("owner")
    cid = (await client.post(f"{A}/classes", json=klass())).json()["id"]
    assert (await client.post(f"{A}/classes/{cid}/batches", json={**later(), **bad})).status_code == 422


async def test_capacity_cannot_drop_below_enrolled_and_cancel_needs_empty_batch(db, client, login_as):
    await login_as("owner")
    batch = await make_batch(db, capacity=3)
    for i in (1, 2):
        r = await client.post("/api/v1/bookings", json={"booking_type": "class", "class_batch_id": str(batch.id),
                                                       "customer": customer(i), "accept_policies": True})
        assert r.status_code == 201
    payload = {"starts_at": batch.starts_at.isoformat(), "ends_at": batch.ends_at.isoformat(), "capacity": 1}
    low = await client.patch(f"{A}/batches/{batch.id}", json=payload)
    assert low.status_code == 409 and "2 seats" in low.json()["detail"]
    assert (await client.patch(f"{A}/batches/{batch.id}", json={**payload, "capacity": 4})).json()["capacity"] == 4

    assert (await client.post(f"{A}/batches/{batch.id}/cancel")).status_code == 409
    students = (await client.get(f"{A}/batches/{batch.id}/students")).json()
    assert sorted(s["name"] for s in students) == ["Customer 1", "Customer 2"]


async def test_empty_batch_can_be_cancelled_and_disappears_publicly(db, client, login_as):
    await login_as("owner")
    cid = (await client.post(f"{A}/classes", json=klass())).json()["id"]
    bid = (await client.post(f"{A}/classes/{cid}/batches", json=later())).json()["id"]
    assert (await client.post(f"{A}/batches/{bid}/cancel")).json()["status"] == "cancelled"
    assert (await client.get("/api/v1/classes/saree-pleating")).json()["batches"] == []
    assert (await client.delete(f"{A}/classes/{cid}")).status_code == 409  # still has a (cancelled) batch


async def test_class_without_batches_can_be_deleted(db, client, login_as):
    await login_as("owner")
    cid = (await client.post(f"{A}/classes", json=klass())).json()["id"]
    assert (await client.patch(f"{A}/classes/{cid}", json={"fee_paise": 300_000})).json()["fee_paise"] == 300_000
    assert (await client.patch(f"{A}/classes/{cid}", json={"fee_paise": None})).status_code == 422
    assert (await client.delete(f"{A}/classes/{cid}")).status_code == 204
    async with db() as s:
        assert not await s.scalar(select(Service.id))
