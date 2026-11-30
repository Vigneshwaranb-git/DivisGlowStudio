import io
import uuid

import pytest
from PIL import Image

from app.core.config import get_settings
from app.db.models import Media, User
from app.main import app
from app.routers.deps import current_user
from app.services.storage import S3Storage, get_storage


class FakeStorage:
    """In-memory stand-in for S3/R2."""

    def __init__(self):
        self.objects: dict[str, bytes] = {}
        self.presigned: list[tuple[str, str, int]] = []

    def presign_post(self, key, content_type, max_bytes, expires=600):
        self.presigned.append((key, content_type, max_bytes))
        return {"url": "https://storage.test/bucket", "fields": {"key": key, "Content-Type": content_type}}

    async def get(self, key):
        return self.objects[key]

    async def put(self, key, data, content_type):
        self.objects[key] = data

    async def delete(self, key):
        self.objects.pop(key, None)

    async def size(self, key):
        return len(self.objects[key]) if key in self.objects else None

    def public_url(self, key):
        return f"https://cdn.test/{key}"


@pytest.fixture
def storage():
    fake = FakeStorage()
    app.dependency_overrides[get_storage] = lambda: fake
    yield fake
    app.dependency_overrides.pop(get_storage, None)


@pytest.fixture
def staff():
    user = User(id=uuid.uuid4(), name="Staff", email="s@example.com", password_hash="x", role="staff")
    app.dependency_overrides[current_user] = lambda: user
    yield user
    app.dependency_overrides.pop(current_user, None)


def jpeg(size=(2000, 1200)) -> bytes:
    buf = io.BytesIO()
    Image.new("RGB", size, (180, 90, 120)).save(buf, format="JPEG")
    return buf.getvalue()


async def test_media_endpoints_require_auth(client):
    for method, path in [("post", "/presign"), ("post", "/complete"), ("get", ""), ("delete", f"/{uuid.uuid4()}")]:
        r = await getattr(client, method)(f"/api/v1/admin/media{path}", **({"json": {}} if method == "post" else {}))
        assert r.status_code == 401, (method, path)


async def test_presign_returns_server_chosen_key_and_size_limit(client, storage, staff):
    r = await client.post("/api/v1/admin/media/presign", json={"content_type": "image/jpeg", "size": 5_000_000})
    assert r.status_code == 200
    body = r.json()
    assert body["key"].startswith("uploads/") and body["key"].endswith(".jpg")
    assert body["max_bytes"] == 10 * 1024 * 1024
    assert storage.presigned == [(body["key"], "image/jpeg", 10 * 1024 * 1024)]


@pytest.mark.parametrize(
    ("payload", "code"),
    [
        ({"content_type": "image/jpeg", "size": 10 * 1024 * 1024 + 1}, 413),
        ({"content_type": "video/mp4", "size": 200 * 1024 * 1024 + 1}, 413),
        ({"content_type": "image/svg+xml", "size": 100}, 415),
        ({"content_type": "application/x-php", "size": 100}, 415),
        ({"content_type": "image/gif", "size": 100}, 415),
        ({"content_type": "image/jpeg", "size": 0}, 422),
    ],
)
async def test_presign_rejects_bad_requests(client, storage, staff, payload, code):
    r = await client.post("/api/v1/admin/media/presign", json=payload)
    assert r.status_code == code
    assert storage.presigned == []


async def test_complete_processes_image_and_removes_original(client, storage, staff, db):
    key = f"uploads/{uuid.uuid4()}.jpg"
    storage.objects[key] = jpeg()

    r = await client.post("/api/v1/admin/media/complete", json={"key": key, "alt_text": "Bridal look"})
    assert r.status_code == 201, r.text
    body = r.json()
    assert body["kind"] == "image"
    assert body["alt_text"] == "Bridal look"
    assert set(body["variants"]) == {"480", "960", "1600"}
    assert body["width"] == 1600
    assert key not in storage.objects  # original (un-watermarked, with metadata) is gone
    for v in body["variants"].values():
        assert v["key"] in storage.objects
        assert Image.open(io.BytesIO(storage.objects[v["key"]])).format == "WEBP"
    async with db() as s:
        assert await s.get(Media, uuid.UUID(body["id"])) is not None


async def test_complete_rejects_and_deletes_fake_image(client, storage, staff, db):
    key = f"uploads/{uuid.uuid4()}.jpg"
    storage.objects[key] = b"<?php system($_GET['c']); ?>"
    r = await client.post("/api/v1/admin/media/complete", json={"key": key})
    assert r.status_code == 422
    assert key not in storage.objects
    assert not any(k.startswith("media/") for k in storage.objects)


@pytest.mark.parametrize("key", ["../etc/passwd", "uploads/../../x.jpg", "media/abc/w480.webp", "uploads/x.jpg", ""])
async def test_complete_rejects_arbitrary_keys(client, storage, staff, db, key):
    r = await client.post("/api/v1/admin/media/complete", json={"key": key})
    assert r.status_code == 422


async def test_complete_missing_upload_is_404(client, storage, staff, db):
    r = await client.post("/api/v1/admin/media/complete", json={"key": f"uploads/{uuid.uuid4()}.jpg"})
    assert r.status_code == 404


async def test_list_and_delete_remove_all_variants(client, storage, staff, db):
    key = f"uploads/{uuid.uuid4()}.jpg"
    storage.objects[key] = jpeg()
    created = (await client.post("/api/v1/admin/media/complete", json={"key": key})).json()

    listed = (await client.get("/api/v1/admin/media")).json()
    assert [m["id"] for m in listed] == [created["id"]]

    assert (await client.delete(f"/api/v1/admin/media/{created['id']}")).status_code == 204
    assert not any(k.startswith("media/") for k in storage.objects)
    assert (await client.get("/api/v1/admin/media")).json() == []
    assert (await client.delete(f"/api/v1/admin/media/{created['id']}")).status_code == 404


def test_s3_presigned_post_enforces_key_type_and_size(monkeypatch):
    monkeypatch.setenv("S3_BUCKET", "bucket")
    monkeypatch.setenv("S3_ACCESS_KEY", "AKIA_TEST")
    monkeypatch.setenv("S3_SECRET_KEY", "secret")
    monkeypatch.setenv("S3_ENDPOINT", "https://acct.r2.cloudflarestorage.com")
    get_settings.cache_clear()
    try:
        post = S3Storage().presign_post("uploads/abc.jpg", "image/jpeg", 1234)
    finally:
        get_settings.cache_clear()
    assert post["fields"]["key"] == "uploads/abc.jpg"
    assert post["fields"]["Content-Type"] == "image/jpeg"
    import base64
    import json

    policy = json.loads(base64.b64decode(post["fields"]["policy"]))
    assert ["content-length-range", 1, 1234] in policy["conditions"]
    assert {"Content-Type": "image/jpeg"} in policy["conditions"]
    assert {"bucket": "bucket"} in policy["conditions"]
