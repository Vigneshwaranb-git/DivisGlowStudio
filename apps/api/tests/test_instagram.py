import io
import uuid
from datetime import UTC, datetime, timedelta

import httpx
import pytest
from PIL import Image
from sqlalchemy import select

from app.core.config import get_settings
from app.db.models import InstagramAccount, InstagramPost, Media, User
from app.main import app
from app.routers.deps import current_user
from app.services import instagram as ig
from app.workers.celery_app import celery_app
from tests.fakes import FakeStorage

BOOTSTRAP = "IGAA-bootstrap-token-0123456789"
NOW = datetime.now(UTC)


def jpeg() -> bytes:
    buf = io.BytesIO()
    Image.new("RGB", (1080, 1080), (170, 90, 110)).save(buf, format="JPEG")
    return buf.getvalue()


def item(i: int, **over) -> dict:
    base = {
        "id": f"1790{i}",
        "caption": f"Bridal look {i}",
        "media_type": "IMAGE",
        "media_url": f"https://scontent.cdninstagram.com/v/img{i}.jpg",
        "permalink": f"https://www.instagram.com/p/POST{i}/",
        "timestamp": f"2026-11-{10 + i:02d}T10:00:00+0000",
    }
    base.update(over)
    return base


class FakeInstagram:
    """MockTransport handler that behaves like graph.instagram.com + its CDN."""

    def __init__(self, items=None, *, auth_error=False, refresh_error=False):
        self.items = items if items is not None else []
        self.auth_error = auth_error
        self.refresh_error = refresh_error
        self.downloads: list[str] = []
        self.requests: list[httpx.Request] = []

    def transport(self) -> httpx.MockTransport:
        return httpx.MockTransport(self.handle)

    def handle(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(request)
        host, path = request.url.host, request.url.path
        if host == "graph.instagram.com":
            if path.endswith("/refresh_access_token"):
                if self.refresh_error:
                    return httpx.Response(400, json={"error": {"message": "nope", "code": 190}})
                return httpx.Response(
                    200,
                    json={"access_token": "REFRESHED-token-0123456789", "expires_in": 5184000},
                )
            if self.auth_error:
                return httpx.Response(
                    400, json={"error": {"message": "Invalid OAuth access token", "code": 190}}
                )
            if path.endswith("/me/media"):
                return httpx.Response(200, json={"data": self.items})
            if path.endswith("/me"):
                return httpx.Response(200, json={"user_id": "1784", "username": "divis_glow_studio"})
        if host.endswith(".cdninstagram.com") or host.endswith(".fbcdn.net"):
            self.downloads.append(str(request.url))
            return httpx.Response(200, content=jpeg())
        return httpx.Response(404)


@pytest.fixture
def ig_env(monkeypatch):
    monkeypatch.setenv("INSTAGRAM_ACCESS_TOKEN", BOOTSTRAP)
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()


# --- token encryption ----------------------------------------------------------------------------


def test_token_is_encrypted_and_roundtrips():
    blob = ig.encrypt_token("secret-token")
    assert "secret-token" not in blob
    assert ig.decrypt_token(blob) == "secret-token"


def test_decrypt_fails_cleanly_after_key_change(monkeypatch):
    blob = ig.encrypt_token("secret-token")
    monkeypatch.setenv("JWT_SECRET", "a-completely-different-secret-value")
    get_settings.cache_clear()
    try:
        with pytest.raises(ig.InstagramError):
            ig.decrypt_token(blob)
    finally:
        get_settings.cache_clear()


# --- sync ----------------------------------------------------------------------------------------


async def test_sync_creates_posts_copies_media_and_is_idempotent(db, ig_env):
    fake = FakeInstagram([item(1), item(2), item(3, media_type="VIDEO",
                          media_url="https://video.cdninstagram.com/v.mp4",
                          thumbnail_url="https://scontent.cdninstagram.com/thumb3.jpg")])
    storage = FakeStorage()
    async with db() as s:
        result = await ig.sync_posts(s, storage, transport=fake.transport())
    assert (result.status, result.created, result.failed) == ("ok", 3, 0)
    assert len(fake.downloads) == 3
    assert "thumb3.jpg" in fake.downloads[2]  # videos use their thumbnail, never the mp4
    assert all("v.mp4" not in d for d in fake.downloads)

    async with db() as s:
        posts = list(await s.scalars(select(InstagramPost).order_by(InstagramPost.instagram_id)))
        assert [p.media_type for p in posts] == ["IMAGE", "IMAGE", "VIDEO"]
        assert all(p.media_id and p.source == "sync" for p in posts)
        media = await s.get(Media, posts[0].media_id)
        assert media.url.startswith("https://cdn.test/media/")  # our storage, not Instagram's CDN
        assert any(k.startswith("media/") for k in storage.objects)
        acct = await s.get(InstagramAccount, "primary")
        assert acct.username == "divis_glow_studio"
        assert acct.access_token_enc and BOOTSTRAP not in acct.access_token_enc
        assert acct.last_sync_status == "ok"

    # second run: caption changed upstream, nothing re-downloaded or duplicated
    fake.items[0]["caption"] = "Edited caption"
    fake.downloads.clear()
    async with db() as s:
        again = await ig.sync_posts(s, storage, transport=fake.transport())
    assert (again.created, again.updated) == (0, 3)
    assert fake.downloads == []
    async with db() as s:
        assert await s.scalar(select(InstagramPost.caption).where(InstagramPost.instagram_id == "17901")) == "Edited caption"
        assert len(list(await s.scalars(select(InstagramPost)))) == 3


async def test_sync_rejects_media_from_untrusted_hosts(db, ig_env):
    fake = FakeInstagram([item(1, media_url="https://evil.example.com/x.jpg"), item(2)])
    async with db() as s:
        result = await ig.sync_posts(s, FakeStorage(), transport=fake.transport())
    assert (result.created, result.failed) == (1, 1)
    assert "untrusted host" in result.errors[0]
    assert fake.downloads == [str(fake.downloads[0])] and "img2" in fake.downloads[0]
    async with db() as s:
        ids = list(await s.scalars(select(InstagramPost.instagram_id)))
    assert ids == ["17902"]  # no broken tile stored for the rejected post


async def test_sync_rejects_non_image_payloads(db, ig_env, monkeypatch):
    fake = FakeInstagram([item(1)])
    orig = fake.handle

    def html_for_cdn(request):
        if request.url.host.endswith("cdninstagram.com"):
            return httpx.Response(200, content=b"<html>not an image</html>")
        return orig(request)

    async with db() as s:
        result = await ig.sync_posts(s, FakeStorage(), transport=httpx.MockTransport(html_for_cdn))
    assert (result.created, result.failed) == (0, 1)


async def test_sync_prunes_old_synced_posts_but_keeps_pinned_and_manual(db, ig_env):
    storage = FakeStorage()
    fake = FakeInstagram([item(1), item(2)])
    async with db() as s:
        await ig.sync_posts(s, storage, transport=fake.transport())
        old = InstagramPost(instagram_id="OLD", source="sync", permalink="https://www.instagram.com/p/OLD/")
        pinned = InstagramPost(instagram_id="PIN", source="sync", is_pinned=True,
                               permalink="https://www.instagram.com/p/PIN/")
        manual = InstagramPost(source="manual", is_pinned=True,
                               permalink="https://www.instagram.com/p/MAN/")
        m = Media(kind="image", storage_key="media/old/w1.webp", url="https://cdn.test/media/old/w1.webp",
                  variants={"1": {"key": "media/old/w1.webp", "url": "u", "width": 1, "height": 1}})
        s.add(m)
        await s.flush()
        old.media_id = m.id
        storage.objects["media/old/w1.webp"] = b"x"
        s.add_all([old, pinned, manual])
        await s.commit()

    async with db() as s:
        result = await ig.sync_posts(s, storage, transport=fake.transport())
    assert result.pruned == 1
    assert "media/old/w1.webp" not in storage.objects  # files removed with the post
    async with db() as s:
        ids = set(await s.scalars(select(InstagramPost.instagram_id)))
    assert {"OLD"}.isdisjoint(ids) and {"PIN", "17901", "17902"} <= ids
    async with db() as s:
        assert await s.scalar(select(InstagramPost.id).where(InstagramPost.source == "manual"))


async def test_empty_response_never_prunes(db, ig_env):
    storage = FakeStorage()
    async with db() as s:
        await ig.sync_posts(s, storage, transport=FakeInstagram([item(1)]).transport())
    async with db() as s:
        result = await ig.sync_posts(s, storage, transport=FakeInstagram([]).transport())
    assert result.pruned == 0
    async with db() as s:
        assert len(list(await s.scalars(select(InstagramPost)))) == 1


async def test_auth_failure_is_recorded_not_raised_and_keeps_existing_posts(db, ig_env):
    storage = FakeStorage()
    async with db() as s:
        await ig.sync_posts(s, storage, transport=FakeInstagram([item(1)]).transport())
    bad = FakeInstagram(auth_error=True)
    async with db() as s:
        result = await ig.sync_posts(s, storage, transport=bad.transport())
    assert result.status == "error"
    async with db() as s:
        acct = await s.get(InstagramAccount, "primary")
        assert acct.last_sync_status == "error"
        assert "Paste a new token" in acct.last_error
        assert len(list(await s.scalars(select(InstagramPost)))) == 1  # site keeps showing posts


async def test_sync_without_token_is_a_noop(db, monkeypatch):
    monkeypatch.delenv("INSTAGRAM_ACCESS_TOKEN", raising=False)
    get_settings.cache_clear()
    async with db() as s:
        result = await ig.sync_posts(s, FakeStorage(), transport=FakeInstagram().transport())
    assert result.status == "not_configured"


# --- token refresh -------------------------------------------------------------------------------


async def make_account(db, ig_env, *, expires_in_days, refreshed_days_ago):
    async with db() as s:
        await ig.set_token(s, BOOTSTRAP, transport=FakeInstagram().transport())
        acct = await s.get(InstagramAccount, "primary")
        acct.token_expires_at = NOW + timedelta(days=expires_in_days) if expires_in_days is not None else None
        acct.token_refreshed_at = NOW - timedelta(days=refreshed_days_ago)
        await s.commit()


async def test_refresh_skipped_when_far_from_expiry(db, ig_env):
    await make_account(db, ig_env, expires_in_days=45, refreshed_days_ago=15)
    fake = FakeInstagram()
    async with db() as s:
        assert await ig.refresh_token_if_needed(s, transport=fake.transport()) == "not_needed"
    assert not any("refresh_access_token" in str(r.url) for r in fake.requests)


async def test_refresh_when_within_20_days_stores_new_encrypted_token(db, ig_env):
    await make_account(db, ig_env, expires_in_days=10, refreshed_days_ago=50)
    async with db() as s:
        assert await ig.refresh_token_if_needed(s, transport=FakeInstagram().transport()) == "refreshed"
    async with db() as s:
        acct = await s.get(InstagramAccount, "primary")
        assert ig.decrypt_token(acct.access_token_enc) == "REFRESHED-token-0123456789"
        assert acct.token_expires_at > NOW + timedelta(days=59)
        assert acct.last_error is None


async def test_refresh_waits_until_token_is_24h_old(db, ig_env):
    await make_account(db, ig_env, expires_in_days=None, refreshed_days_ago=0)
    fake = FakeInstagram()
    async with db() as s:
        assert await ig.refresh_token_if_needed(s, transport=fake.transport()) == "too_new"
    assert not any("refresh_access_token" in str(r.url) for r in fake.requests)


async def test_expired_token_cannot_be_refreshed_and_flags_attention(db, ig_env):
    await make_account(db, ig_env, expires_in_days=-1, refreshed_days_ago=61)
    async with db() as s:
        assert await ig.refresh_token_if_needed(s, transport=FakeInstagram().transport()) == "expired"
    async with db() as s:
        assert "expired" in (await s.get(InstagramAccount, "primary")).last_error


async def test_refresh_rejection_is_recorded(db, ig_env):
    await make_account(db, ig_env, expires_in_days=5, refreshed_days_ago=55)
    async with db() as s:
        out = await ig.refresh_token_if_needed(s, transport=FakeInstagram(refresh_error=True).transport())
    assert out == "error"
    async with db() as s:
        assert "rejected" in (await s.get(InstagramAccount, "primary")).last_error


async def test_refresh_not_configured(db, monkeypatch):
    monkeypatch.delenv("INSTAGRAM_ACCESS_TOKEN", raising=False)
    get_settings.cache_clear()
    async with db() as s:
        assert await ig.refresh_token_if_needed(s) == "not_configured"


# --- worker schedule -----------------------------------------------------------------------------


def test_beat_schedule_syncs_every_6_hours_and_checks_token_daily():
    sched = celery_app.conf.beat_schedule
    sync = sched["instagram-sync"]["schedule"]
    assert sync.hour == {0, 6, 12, 18} and sync.minute == {0}
    refresh = sched["instagram-token-refresh"]["schedule"]
    assert refresh.hour == {3} and refresh.minute == {30}
    assert {"instagram.sync", "instagram.refresh_token"} <= {v["task"] for v in sched.values()}
    assert celery_app.conf.timezone == "Asia/Kolkata"


# --- public feed ---------------------------------------------------------------------------------


async def add_post(s, n, *, posted_days_ago=0, **over):
    m = Media(kind="image", storage_key=f"media/{n}/w1.webp", url=f"https://cdn.test/{n}.webp",
              width=1080, height=1080, variants={"1080": {"key": f"secret/{n}", "url": f"https://cdn.test/{n}.webp",
                                                         "width": 1080, "height": 1080}})
    s.add(m)
    await s.flush()
    p = InstagramPost(instagram_id=f"id{n}", source="sync", permalink=f"https://www.instagram.com/p/{n}/",
                      posted_at=NOW - timedelta(days=posted_days_ago), media_id=m.id, **over)
    s.add(p)
    return p


async def test_public_feed_orders_pinned_then_newest_and_hides_hidden(client, db):
    async with db() as s:
        await add_post(s, "new", posted_days_ago=1)
        await add_post(s, "old", posted_days_ago=9)
        await add_post(s, "hidden", posted_days_ago=0, is_hidden=True)
        await add_post(s, "pinned", posted_days_ago=30, is_pinned=True, pin_order=0)
        s.add(InstagramAccount(key="primary", username="divis_glow_studio"))
        await s.commit()
    r = await client.get("/api/v1/instagram")
    assert r.status_code == 200
    body = r.json()
    assert body["username"] == "divis_glow_studio"
    assert [i["permalink"].split("/")[-2] for i in body["items"]] == ["pinned", "new", "old"]
    assert "secret" not in r.text  # storage keys never leak
    assert "max-age" in r.headers["cache-control"]
    assert len((await client.get("/api/v1/instagram", params={"limit": 1})).json()["items"]) == 1
    assert (await client.get("/api/v1/instagram", params={"limit": 13})).status_code == 422


async def test_public_feed_skips_posts_without_media_and_works_when_empty(client, db):
    assert (await client.get("/api/v1/instagram")).json() == {"username": None, "items": []}
    async with db() as s:
        s.add(InstagramPost(instagram_id="x", permalink="https://www.instagram.com/p/x/"))
        await s.commit()
    assert (await client.get("/api/v1/instagram")).json()["items"] == []


# --- admin ---------------------------------------------------------------------------------------


@pytest.fixture
def as_user():
    def use(role):
        user = User(id=uuid.uuid4(), name="U", email="u@example.com", password_hash="x", role=role)
        app.dependency_overrides[current_user] = lambda: user
        return user

    yield use
    app.dependency_overrides.pop(current_user, None)


async def test_admin_endpoints_require_login(client, db):
    for method, path in [("get", ""), ("post", "/posts"), ("post", "/sync"), ("put", "/token")]:
        r = await getattr(client, method)(f"/api/v1/admin/instagram{path}", **({"json": {}} if method != "get" else {}))
        assert r.status_code == 401, (method, path)


async def test_admin_hand_picks_a_post_and_validates_input(client, db, as_user):
    as_user("staff")
    async with db() as s:
        m = Media(kind="image", storage_key="k", url="https://cdn.test/a.webp")
        v = Media(kind="video", storage_key="v", url="https://cdn.test/v.mp4")
        s.add_all([m, v])
        await s.commit()
        media_id, video_id = m.id, v.id

    ok = await client.post("/api/v1/admin/instagram/posts", json={
        "permalink": "https://www.instagram.com/p/ABC123/", "media_id": str(media_id), "caption": "Bride"})
    assert ok.status_code == 201
    assert ok.json()["source"] == "manual" and ok.json()["is_pinned"] is True

    for bad in (
        {"permalink": "https://evil.com/p/ABC/", "media_id": str(media_id)},
        {"permalink": "https://www.instagram.com/someone/", "media_id": str(media_id)},
        {"permalink": "javascript:alert(1)", "media_id": str(media_id)},
        {"permalink": "https://www.instagram.com/p/ABC123/", "media_id": str(video_id)},
        {"permalink": "https://www.instagram.com/p/ABC123/", "media_id": str(uuid.uuid4())},
    ):
        assert (await client.post("/api/v1/admin/instagram/posts", json=bad)).status_code == 422, bad

    feed = (await client.get("/api/v1/instagram")).json()
    assert [i["permalink"] for i in feed["items"]] == ["https://www.instagram.com/p/ABC123/"]


async def test_admin_can_hide_pin_and_delete_rules(client, db, as_user):
    as_user("staff")
    async with db() as s:
        synced = await add_post(s, "s1")
        manual = InstagramPost(source="manual", permalink="https://www.instagram.com/p/MAN/")
        s.add(manual)
        await s.commit()
        sid, mid = synced.id, manual.id

    hidden = await client.patch(f"/api/v1/admin/instagram/posts/{sid}", json={"is_hidden": True})
    assert hidden.json()["is_hidden"] is True
    assert (await client.get("/api/v1/instagram")).json()["items"] == []
    assert (await client.delete(f"/api/v1/admin/instagram/posts/{sid}")).status_code == 409  # synced
    assert (await client.delete(f"/api/v1/admin/instagram/posts/{mid}")).status_code == 204
    assert (await client.patch(f"/api/v1/admin/instagram/posts/{uuid.uuid4()}", json={})).status_code == 404

    view = (await client.get("/api/v1/admin/instagram")).json()
    assert view["account"]["connected"] is False
    assert [p["id"] for p in view["posts"]] == [str(sid)]


async def test_only_owner_can_replace_token(client, db, as_user, monkeypatch):
    async def fake_set_token(session, token, **kw):
        acct = InstagramAccount(key="primary", username="divis_glow_studio",
                                access_token_enc=ig.encrypt_token(token),
                                token_expires_at=NOW + timedelta(days=60))
        session.add(acct)
        await session.flush()
        return acct

    monkeypatch.setattr(ig, "set_token", fake_set_token)
    payload = {"access_token": "IGAA-brand-new-long-lived-token"}

    as_user("staff")
    assert (await client.put("/api/v1/admin/instagram/token", json=payload)).status_code == 403
    as_user("owner")
    r = await client.put("/api/v1/admin/instagram/token", json=payload)
    assert r.status_code == 200
    assert r.json()["connected"] is True and "access_token" not in r.text
    assert (await client.put("/api/v1/admin/instagram/token", json={"access_token": "short"})).status_code == 422


async def test_replace_token_reports_instagram_rejection(client, db, as_user, monkeypatch):
    async def reject(session, token, **kw):
        raise ig.InstagramAuthError("Invalid OAuth access token")

    monkeypatch.setattr(ig, "set_token", reject)
    as_user("owner")
    r = await client.put("/api/v1/admin/instagram/token", json={"access_token": "x" * 30})
    assert r.status_code == 422 and "rejected" in r.json()["detail"]


async def test_sync_now_queues_or_reports_worker_down(client, db, as_user, monkeypatch):
    as_user("staff")
    import app.routers.admin.instagram as admin_ig

    monkeypatch.setattr(admin_ig, "enqueue_instagram_sync", lambda: True)
    assert (await client.post("/api/v1/admin/instagram/sync")).status_code == 202
    monkeypatch.setattr(admin_ig, "enqueue_instagram_sync", lambda: False)
    assert (await client.post("/api/v1/admin/instagram/sync")).status_code == 503


async def test_status_flags_attention_when_token_expires_soon_or_errors(client, db, as_user):
    as_user("staff")
    async with db() as s:
        s.add(InstagramAccount(key="primary", username="u", access_token_enc="x",
                               token_expires_at=NOW + timedelta(days=3)))
        await s.commit()
    assert (await client.get("/api/v1/admin/instagram")).json()["account"]["needs_attention"] is True
