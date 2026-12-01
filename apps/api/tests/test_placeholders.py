import base64
import io
import json

from PIL import Image

from app.db.check_launch import find_placeholders
from app.db.models import GalleryItem, Media
from app.db.seed_placeholders import main as seed_main
from app.services.images import process_image


def test_processed_image_has_a_tiny_blur_preview():
    buf = io.BytesIO()
    Image.new("RGB", (1600, 1000), (180, 90, 120)).save(buf, format="JPEG")
    out = process_image(buf.getvalue())
    assert out.blur_data_url.startswith("data:image/webp;base64,")
    raw = base64.b64decode(out.blur_data_url.split(",", 1)[1])
    assert len(raw) < 600  # inlined into HTML, so it must stay tiny
    assert max(Image.open(io.BytesIO(raw)).size) <= 16


async def test_public_media_exposes_placeholder_flag_and_blur(client, db):
    async with db() as s:
        m = Media(kind="image", storage_key="k", url="/placeholders/a.jpg", width=10, height=10,
                  is_placeholder=True, blur_data_url="data:image/webp;base64,AAAA")
        real = Media(kind="image", storage_key="r", url="https://cdn.test/r.webp")
        s.add_all([m, real])
        await s.flush()
        s.add_all([GalleryItem(media_id=m.id, category="bridal", sort_order=0),
                   GalleryItem(media_id=real.id, category="bridal", sort_order=1)])
        await s.commit()
    items = (await client.get("/api/v1/gallery")).json()["items"]
    assert [i["media"]["is_placeholder"] for i in items] == [True, False]
    assert items[0]["media"]["blur_data_url"] == "data:image/webp;base64,AAAA"


async def test_launch_check_lists_every_placeholder_and_passes_when_clean(db):
    async with db() as s:
        assert await find_placeholders(s) == []
        m = Media(kind="image", storage_key="k", url="/placeholders/a.jpg", is_placeholder=True)
        s.add(m)
        await s.flush()
        s.add(GalleryItem(media_id=m.id, category="bridal"))
        await s.commit()
        found = await find_placeholders(s)
    assert len(found) == 1 and "gallery x1" in found[0][1]


async def test_seed_placeholders_flags_everything_and_is_idempotent(db, tmp_path, monkeypatch):
    import app.db.seed_placeholders as sp

    monkeypatch.setattr(sp, "SessionLocal", db)
    manifest = tmp_path / "placeholders.json"
    manifest.write_text(json.dumps([
        {"id": "b1", "file": "b1.jpg", "kind": "image", "gallery": "bridal",
         "width": 1200, "height": 1600, "alt": "Sample bride", "blurDataURL": "data:image/webp;base64,AA"},
        {"id": "hero", "file": "hero.mp4", "kind": "video"},
        {"id": "pleat", "file": "pleat.jpg", "kind": "image"},  # not a gallery image
    ]))
    await seed_main(manifest)
    await seed_main(manifest)
    async with db() as s:
        found = await find_placeholders(s)
    assert len(found) == 1
