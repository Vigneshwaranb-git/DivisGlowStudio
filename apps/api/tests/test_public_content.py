import uuid
from datetime import UTC, datetime, timedelta

import httpx

from app.db.models import (
    Booking,
    Class,
    ClassBatch,
    Customer,
    Faq,
    GalleryItem,
    Media,
    Service,
    ServiceAddon,
    ServiceCategory,
    SiteSetting,
)
from app.db.models import (
    Testimonial as GuestReview,
)
from app.services.revalidate import revalidate

NOW = datetime.now(UTC)


async def seed_catalog(factory):
    async with factory() as s:
        cat = ServiceCategory(name="Bridal", slug="bridal", sort_order=0)
        s.add(cat)
        await s.flush()
        live = Service(category_id=cat.id, name="Live", slug="live", base_price_paise=500_000)
        hidden = Service(
            category_id=cat.id, name="Hidden", slug="hidden", base_price_paise=1, is_active=False
        )
        s.add_all([live, hidden])
        await s.flush()
        s.add_all(
            [
                ServiceAddon(service_id=live.id, name="Extra person", price_paise=50_000),
                ServiceAddon(
                    service_id=live.id, name="Retired", price_paise=1, is_active=False
                ),
            ]
        )
        await s.commit()
        return live


async def test_services_list_hides_inactive_and_retired_addons(client, db):
    await seed_catalog(db)
    r = await client.get("/api/v1/services")
    assert r.status_code == 200
    body = r.json()
    assert [x["slug"] for x in body] == ["live"]
    assert body[0]["category"] == "bridal"
    assert [a["name"] for a in body[0]["addons"]] == ["Extra person"]
    assert "max-age" in r.headers["cache-control"]


async def test_service_detail_and_404(client, db):
    await seed_catalog(db)
    assert (await client.get("/api/v1/services/live")).json()["base_price_paise"] == 500_000
    assert (await client.get("/api/v1/services/hidden")).status_code == 404
    assert (await client.get("/api/v1/services/nope")).status_code == 404


async def make_customer(s, n):
    c = Customer(name=f"C{n}", phone=f"98765432{n:02d}")
    s.add(c)
    await s.flush()
    return c


def booking(customer, batch, status, hold=None, ref="X"):
    return Booking(
        ref_code=f"{ref}-{uuid.uuid4().hex[:6]}",
        customer_id=customer.id,
        booking_type="class",
        class_batch_id=batch.id,
        status=status,
        hold_expires_at=hold,
    )


async def test_classes_show_upcoming_batches_with_correct_seats_left(client, db):
    async with db() as s:
        klass = Class(name="Pleating", slug="pleating", fee_paise=250_000)
        s.add(klass)
        await s.flush()
        past = ClassBatch(
            class_id=klass.id, starts_at=NOW - timedelta(days=2), ends_at=NOW - timedelta(days=2),
            capacity=5,
        )
        cancelled = ClassBatch(
            class_id=klass.id, starts_at=NOW + timedelta(days=9), ends_at=NOW + timedelta(days=9),
            capacity=5, status="cancelled",
        )
        later = ClassBatch(
            class_id=klass.id, starts_at=NOW + timedelta(days=20), ends_at=NOW + timedelta(days=20),
            capacity=4, fee_paise_override=300_000,
        )
        soon = ClassBatch(
            class_id=klass.id, starts_at=NOW + timedelta(days=10), ends_at=NOW + timedelta(days=10),
            capacity=4,
        )
        s.add_all([past, cancelled, later, soon])
        await s.flush()
        c = [await make_customer(s, i) for i in range(6)]
        s.add_all(
            [
                booking(c[0], soon, "confirmed"),
                booking(c[1], soon, "held", hold=NOW + timedelta(hours=1)),  # counts (long enough to outlive a slow full-suite run)
                booking(c[2], soon, "held", hold=NOW - timedelta(minutes=5)),  # expired: no
                booking(c[3], soon, "cancelled"),  # no
                booking(c[4], soon, "pending_approval"),  # counts
            ]
        )
        await s.commit()

    r = await client.get("/api/v1/classes")
    assert r.status_code == 200
    batches = r.json()[0]["batches"]
    assert len(batches) == 2  # past and cancelled are not listed
    assert [b["seats_left"] for b in batches] == [1, 4]  # ordered by date; 3 occupy the first
    assert [b["fee_paise"] for b in batches] == [250_000, 300_000]  # override applies

    detail = await client.get("/api/v1/classes/pleating")
    assert detail.status_code == 200
    assert (await client.get("/api/v1/classes/missing")).status_code == 404


async def test_full_batch_reports_zero_seats(client, db):
    async with db() as s:
        klass = Class(name="K", slug="k", fee_paise=1)
        s.add(klass)
        await s.flush()
        full = ClassBatch(
            class_id=klass.id, starts_at=NOW + timedelta(days=3), ends_at=NOW + timedelta(days=3),
            capacity=3, status="full",
        )
        s.add(full)
        await s.commit()
    assert (await client.get("/api/v1/classes")).json()[0]["batches"][0]["seats_left"] == 0


async def add_media(s, name="a"):
    m = Media(
        kind="image",
        storage_key=f"media/{name}/w1600.webp",
        url=f"https://cdn.test/{name}.webp",
        width=1600,
        height=1000,
        alt_text=name,
        variants={"1600": {"key": f"secret/{name}", "url": f"https://cdn.test/{name}.webp",
                           "width": 1600, "height": 1000}},
    )
    s.add(m)
    await s.flush()
    return m


async def test_gallery_filters_paginates_and_hides_internal_keys(client, db):
    async with db() as s:
        for i in range(3):
            m = await add_media(s, f"b{i}")
            s.add(GalleryItem(media_id=m.id, category="bridal", sort_order=i, caption=f"c{i}"))
        m = await add_media(s, "party")
        s.add(GalleryItem(media_id=m.id, category="party"))
        m = await add_media(s, "draft")
        s.add(GalleryItem(media_id=m.id, category="bridal", is_published=False))
        await s.commit()

    r = await client.get("/api/v1/gallery", params={"category": "bridal", "page_size": 2})
    body = r.json()
    assert body["total"] == 3  # unpublished excluded
    assert len(body["items"]) == 2
    assert [i["caption"] for i in body["items"]] == ["c0", "c1"]
    page2 = (await client.get("/api/v1/gallery", params={"category": "bridal", "page_size": 2, "page": 2})).json()
    assert [i["caption"] for i in page2["items"]] == ["c2"]
    assert "key" not in body["items"][0]["media"]["variants"]["1600"]
    assert "secret" not in r.text
    assert (await client.get("/api/v1/gallery", params={"page_size": 101})).status_code == 422


async def test_testimonials_only_published_and_filterable(client, db):
    live = await seed_catalog(db)
    async with db() as s:
        s.add_all(
            [
                GuestReview(customer_name="A", rating=5, body="great", is_published=True,
                            service_id=live.id),
                GuestReview(customer_name="B", rating=4, body="ok", is_published=True),
                GuestReview(customer_name="Hidden", rating=1, body="no", is_published=False),
            ]
        )
        await s.commit()
    names = {t["customer_name"] for t in (await client.get("/api/v1/testimonials")).json()}
    assert names == {"A", "B"}
    only = (await client.get("/api/v1/testimonials", params={"service": "live"})).json()
    assert [t["customer_name"] for t in only] == ["A"]
    assert only[0]["service_slug"] == "live"


async def test_faqs_grouped_ordered_and_published_only(client, db):
    async with db() as s:
        s.add_all(
            [
                Faq(group_name="Classes", question="q3", answer_md="a", sort_order=1),
                Faq(group_name="Bridal", question="q2", answer_md="a", sort_order=2),
                Faq(group_name="Bridal", question="q1", answer_md="a", sort_order=1),
                Faq(group_name="Bridal", question="draft", answer_md="a", is_published=False),
            ]
        )
        await s.commit()
    got = [(f["group"], f["question"]) for f in (await client.get("/api/v1/faqs")).json()]
    assert got == [("Bridal", "q1"), ("Bridal", "q2"), ("Classes", "q3")]


async def test_public_settings_whitelist_never_leaks_private_keys(client, db):
    async with db() as s:
        s.add_all(
            [
                SiteSetting(key="business", value={"phone": "+910000000000"}),
                SiteSetting(key="hours", value=[{"days": "Mon", "opens": "09:00", "closes": "17:00"}]),
                SiteSetting(key="advance_percent_default", value=30),
                SiteSetting(key="notification_templates", value={"secret": "x"}),
            ]
        )
        await s.commit()
    r = await client.get("/api/v1/settings/public")
    assert set(r.json()) == {"business", "hours"}
    assert "notification_templates" not in r.text


async def test_empty_database_returns_empty_collections(client, db):
    assert (await client.get("/api/v1/services")).json() == []
    assert (await client.get("/api/v1/classes")).json() == []
    assert (await client.get("/api/v1/faqs")).json() == []
    assert (await client.get("/api/v1/testimonials")).json() == []
    assert (await client.get("/api/v1/gallery")).json()["items"] == []
    assert (await client.get("/api/v1/settings/public")).json() == {}


async def test_revalidate_posts_secret_and_only_known_tags(monkeypatch):
    monkeypatch.setenv("FRONTEND_REVALIDATE_URL", "http://web.test/api/revalidate")
    monkeypatch.setenv("REVALIDATE_SECRET", "s3cret")
    seen = {}

    def handler(request: httpx.Request) -> httpx.Response:
        seen["secret"] = request.headers["x-revalidate-secret"]
        seen["body"] = request.read()
        return httpx.Response(200, json={"ok": True})

    ok = await revalidate("classes", "services", "bogus", transport=httpx.MockTransport(handler))
    assert ok is True
    assert seen["secret"] == "s3cret"
    assert seen["body"] == b'{"tags":["classes","services"]}'


async def test_revalidate_never_raises_and_noops_without_config(monkeypatch):
    monkeypatch.delenv("FRONTEND_REVALIDATE_URL", raising=False)
    assert await revalidate("services") is False

    monkeypatch.setenv("FRONTEND_REVALIDATE_URL", "http://web.test/api/revalidate")
    monkeypatch.setenv("REVALIDATE_SECRET", "x")

    def boom(request):
        raise httpx.ConnectError("down")

    assert await revalidate("services", transport=httpx.MockTransport(boom)) is False
    assert await revalidate("not-a-tag", transport=httpx.MockTransport(boom)) is False


async def test_gallery_before_only_returns_only_pairs(client, db):
    async with db() as s:
        a = await add_media(s, "after")
        b = await add_media(s, "before")
        c = await add_media(s, "plain")
        s.add_all([
            GalleryItem(media_id=a.id, before_media_id=b.id, category="bridal", caption="pair"),
            GalleryItem(media_id=c.id, category="bridal", caption="single"),
        ])
        await s.commit()
    body = (await client.get("/api/v1/gallery", params={"before_only": "true"})).json()
    assert [i["caption"] for i in body["items"]] == ["pair"]
    assert body["total"] == 1
    assert body["items"][0]["before"]["url"].endswith("before.webp")
    assert (await client.get("/api/v1/gallery")).json()["total"] == 2
