import uuid

import pytest

from app.db.models import Enquiry, Media
from tests.booking_helpers import make_service

A = "/api/v1/admin"
NO_SUCH = "3f2b1c9e-0000-4000-8000-000000000000"


async def media(db, name="a") -> str:
    async with db() as s:
        m = Media(kind="image", storage_key=name, url=f"https://cdn.test/{name}.webp", width=10, height=10)
        s.add(m)
        await s.commit()
        return str(m.id)


# --- access --------------------------------------------------------------------------------------


async def test_staff_can_manage_content_but_not_coupons_or_settings(db, client, login_as):
    for path in ("/faqs", "/reviews", "/gallery", "/enquiries", "/coupons", "/settings"):
        assert (await client.get(f"{A}{path}")).status_code == 401
    await login_as("staff")
    for path in ("/faqs", "/reviews", "/gallery", "/enquiries"):
        assert (await client.get(f"{A}{path}")).status_code == 200, path
    for path in ("/coupons", "/settings"):
        assert (await client.get(f"{A}{path}")).status_code == 403, path
    assert (await client.put(f"{A}/settings/business", json={"value": {}})).status_code == 403


# --- FAQs and reviews ----------------------------------------------------------------------------


async def test_faq_crud_reaches_the_public_site(db, client, login_as, spy):
    await login_as("staff")
    f = (await client.post(f"{A}/faqs", json={"group_name": "Bridal", "question": "Do you travel?", "answer_md": "Yes, within Tamil Nadu."})).json()
    assert [q["question"] for q in (await client.get("/api/v1/faqs")).json()] == ["Do you travel?"]
    await client.put(f"{A}/faqs/{f['id']}", json={**f, "is_published": False})
    assert (await client.get("/api/v1/faqs")).json() == []
    assert (await client.post(f"{A}/faqs", json={"group_name": "B", "question": "x", "answer_md": ""})).status_code == 422
    assert (await client.delete(f"{A}/faqs/{f['id']}")).status_code == 204
    assert (await client.delete(f"{A}/faqs/{f['id']}")).status_code == 404
    assert spy.count(("faqs",)) == 3


async def test_reviews_are_hidden_until_approved(db, client, login_as, spy):
    await login_as("staff")
    r = (await client.post(f"{A}/reviews", json={"customer_name": "Asha", "rating": 5, "body": "Lovely work"})).json()
    assert r["is_published"] is False and (await client.get("/api/v1/testimonials")).json() == []
    await client.put(f"{A}/reviews/{r['id']}", json={**{k: r[k] for k in ("customer_name", "rating", "body")}, "is_published": True})
    assert [t["customer_name"] for t in (await client.get("/api/v1/testimonials")).json()] == ["Asha"]
    for bad in ({"rating": 0}, {"rating": 6}, {"body": ""}, {"service_id": NO_SUCH}, {"media_id": NO_SUCH}):
        payload = {"customer_name": "A B", "rating": 5, "body": "ok", **bad}
        assert (await client.post(f"{A}/reviews", json=payload)).status_code == 422, bad
    assert ("testimonials",) in spy


# --- gallery -------------------------------------------------------------------------------------


async def test_gallery_manager_order_featuring_and_validation(db, client, login_as, spy):
    await login_as("staff")
    ids = []
    for n in ("one", "two", "three"):
        mid = await media(db, n)
        g = await client.post(f"{A}/gallery", json={"media_id": mid, "category": "bridal", "caption": n})
        assert g.status_code == 201 and g.json()["url"] == f"https://cdn.test/{n}.webp"
        ids.append(g.json()["id"])
    assert len((await client.get("/api/v1/gallery")).json()["items"]) == 3

    assert (await client.post(f"{A}/gallery/reorder", json={"ids": list(reversed(ids))})).status_code == 204
    public = [i["caption"] for i in (await client.get("/api/v1/gallery")).json()["items"]]
    assert public == ["three", "two", "one"]
    assert (await client.post(f"{A}/gallery/reorder", json={"ids": [NO_SUCH]})).status_code == 422

    bad_cat = await client.post(f"{A}/gallery", json={"media_id": await media(db, "x"), "category": "nonsense"})
    bad_media = await client.post(f"{A}/gallery", json={"media_id": NO_SUCH, "category": "bridal"})
    assert bad_cat.status_code == 422 and bad_media.status_code == 422

    item = (await client.get(f"{A}/gallery")).json()[0]
    hidden = await client.put(f"{A}/gallery/{item['id']}", json={**{k: item[k] for k in ("media_id", "category", "caption", "look_name", "before_media_id", "is_featured", "sort_order")}, "is_published": False})
    assert hidden.status_code == 200
    assert len((await client.get("/api/v1/gallery")).json()["items"]) == 2
    assert (await client.delete(f"{A}/gallery/{item['id']}")).status_code == 204
    assert ("gallery",) in spy


async def test_before_after_pair_through_the_admin(db, client, login_as):
    await login_as("staff")
    after, before = await media(db, "after"), await media(db, "before")
    await client.post(f"{A}/gallery", json={"media_id": after, "before_media_id": before, "category": "bridal", "look_name": "Classic"})
    pair = (await client.get("/api/v1/gallery", params={"before_only": "true"})).json()["items"][0]
    assert pair["before"]["url"].endswith("before.webp") and pair["look_name"] == "Classic"


# --- coupons -------------------------------------------------------------------------------------


async def test_coupons_are_normalised_validated_and_usable(db, client, login_as):
    await login_as("owner")
    c = await client.post(f"{A}/coupons", json={"code": " glow10 ", "kind": "percent", "value": 10})
    assert c.status_code == 201 and c.json()["code"] == "GLOW10" and c.json()["used_count"] == 0
    assert (await client.post(f"{A}/coupons", json={"code": "GLOW10", "kind": "flat", "value": 5})).status_code == 409
    for bad in ({"code": "no spaces!"}, {"kind": "percent", "value": 101}, {"value": 0},
                {"valid_from": "2030-02-01T00:00:00+00:00", "valid_to": "2030-01-01T00:00:00+00:00"}):
        payload = {"code": "ABC123", "kind": "flat", "value": 100, **bad}
        assert (await client.post(f"{A}/coupons", json=payload)).status_code == 422, bad

    svc = await make_service(db, price=1_000_000)
    quote = (await client.post("/api/v1/coupons/validate", json={"code": "glow10", "service_id": str(svc.id)})).json()
    assert quote == {"valid": True, "discount_paise": 100_000, "message": "Coupon applied"}

    only_other = await client.post(f"{A}/coupons", json={"code": "ONLYOTHER", "kind": "flat", "value": 100, "service_ids": [NO_SUCH]})
    bad_scope = (await client.post("/api/v1/coupons/validate", json={"code": "ONLYOTHER", "service_id": str(svc.id)})).json()
    assert only_other.status_code == 201 and bad_scope["valid"] is False


async def test_used_coupon_cannot_be_deleted_or_limited_below_its_use(db, client, login_as):
    await login_as("owner")
    svc = await make_service(db, max_per_day=5)
    c = (await client.post(f"{A}/coupons", json={"code": "USED", "kind": "flat", "value": 1000, "max_uses": 5})).json()
    from tests.booking_helpers import service_payload

    for i in (1, 2):
        assert (await client.post("/api/v1/bookings", json=service_payload(svc.id, i, coupon_code="used"))).status_code == 201
    assert (await client.delete(f"{A}/coupons/{c['id']}")).status_code == 409  # used: deactivate instead
    base = {"code": "USED", "kind": "flat", "value": 1000}
    low = await client.put(f"{A}/coupons/{c['id']}", json={**base, "max_uses": 1})  # already used twice
    assert low.status_code == 409 and "2 times" in low.json()["detail"]
    ok = await client.put(f"{A}/coupons/{c['id']}", json={**base, "max_uses": 2, "is_active": False})
    assert ok.status_code == 200 and ok.json()["used_count"] == 2 and ok.json()["is_active"] is False
    unused = (await client.post(f"{A}/coupons", json={"code": "UNUSED", "kind": "flat", "value": 1})).json()
    assert (await client.delete(f"{A}/coupons/{unused['id']}")).status_code == 204


# --- enquiries -----------------------------------------------------------------------------------


async def test_enquiry_inbox_filters_and_status_changes(db, client, login_as):
    await login_as("staff")
    async with db() as s:
        s.add_all([Enquiry(name="A", phone="9876543210", message="hi"), Enquiry(name="B", phone="9876543211", status="closed")])
        await s.commit()
    assert [e["name"] for e in (await client.get(f"{A}/enquiries", params={"status": "new"})).json()] == ["A"]
    eid = (await client.get(f"{A}/enquiries", params={"status": "new"})).json()[0]["id"]
    done = await client.patch(f"{A}/enquiries/{eid}", json={"status": "contacted"})
    assert done.json()["status"] == "contacted"
    assert (await client.patch(f"{A}/enquiries/{eid}", json={"status": "bogus"})).status_code == 422
    assert (await client.patch(f"{A}/enquiries/{uuid.uuid4()}", json={"status": "new"})).status_code == 404
    assert (await client.patch(f"{A}/enquiries/{eid}", json={"status": "converted", "booking_id": NO_SUCH})).status_code == 422


# --- site settings -------------------------------------------------------------------------------


async def test_site_settings_are_validated_stored_and_published(db, client, login_as, spy):
    await login_as("owner")
    biz = {"phone": "+91 98765 43210", "email": "hello@example.com",
           "address": {"street": "1 Main Rd", "locality": "Salem", "region": "Tamil Nadu", "postal_code": "636001"},
           "geo": {"lat": 11.65, "lng": 78.16}, "social": {"instagram": "divis_glow_studio", "facebook": "https://facebook.com/x"}}
    assert (await client.put(f"{A}/settings/business", json={"value": biz})).status_code == 200
    await client.put(f"{A}/settings/hours", json={"value": [{"days": "Mon-Sat", "opens": "09:00", "closes": "19:00"}]})
    await client.put(f"{A}/settings/announcement", json={"value": {"text": "Booking for 2027 is open", "href": "/book"}})
    await client.put(f"{A}/settings/hero", json={"value": {"headline": "Glow", "video_url": "/placeholders/hero-video.mp4"}})
    await client.put(f"{A}/settings/advance_percent_default", json={"value": 40})

    public = (await client.get("/api/v1/settings/public")).json()
    assert set(public) == {"business", "hours", "announcement", "hero"}  # advance % stays private
    assert public["business"]["address"]["postal_code"] == "636001" and public["hero"]["headline"] == "Glow"
    assert (await client.get(f"{A}/settings")).json()["advance_percent_default"] == 40
    assert spy.count(("settings",)) == 5


@pytest.mark.parametrize(
    ("key", "value"),
    [("business", {"phone": "call me"}), ("business", {"social": {"facebook": "javascript:alert(1)"}}),
     ("business", {"map_url": "data:text/html,x"}), ("business", {"geo": {"lat": 120, "lng": 0}}),
     ("business", {"email": "not-an-email"}), ("business", {"social": {"instagram": "has spaces"}}),
     ("hours", [{"days": "Mon", "opens": "9am", "closes": "17:00"}]),
     ("announcement", {"text": "x", "href": "javascript:alert(1)"}), ("announcement", {"text": "x" * 161}),
     ("hero", {"video_url": "javascript:alert(1)"}), ("advance_percent_default", 0), ("advance_percent_default", 101),
     ("stats", [{"label": "a", "value": "1"}] * 7)],
)
async def test_settings_reject_unsafe_or_malformed_values(db, client, login_as, key, value):
    await login_as("owner")
    assert (await client.put(f"{A}/settings/{key}", json={"value": value})).status_code == 422


async def test_unknown_setting_keys_are_refused(db, client, login_as):
    await login_as("owner")
    assert (await client.put(f"{A}/settings/jwt_secret", json={"value": "x"})).status_code == 404
