"""Load the web app's placeholder manifest as flagged Media + gallery items (local dev only).

Usage: python -m app.db.seed_placeholders [path/to/placeholders.json]
Every row is marked is_placeholder=true so the launch check (app.db.check_launch) fails until
real media replaces it. Refuses to run in production.
"""

import asyncio
import json
import os
import sys
from pathlib import Path

from sqlalchemy import select

from app.db.models import GalleryItem, Media
from app.db.session import SessionLocal

DEFAULT = Path(__file__).resolve().parents[4] / "apps/web/public/placeholders/placeholders.json"


async def main(path: Path) -> None:
    if os.environ.get("ENVIRONMENT") == "production":
        raise SystemExit("Refusing to seed placeholders in production")
    items = json.loads(path.read_text(encoding="utf-8"))
    async with SessionLocal() as s:
        for n, it in enumerate(items):
            if it.get("kind") != "image" or not it.get("gallery"):
                continue
            url = f"/placeholders/{it['file']}"
            if await s.scalar(select(Media.id).where(Media.url == url)):
                continue
            media = Media(
                kind="image",
                storage_key=f"placeholders/{it['file']}",
                url=url,
                width=it.get("width"),
                height=it.get("height"),
                alt_text=it.get("alt"),
                blur_data_url=it.get("blurDataURL"),
                is_placeholder=True,
                status="published",
            )
            s.add(media)
            await s.flush()
            s.add(
                GalleryItem(
                    media_id=media.id,
                    category=it["gallery"],
                    caption="Sample image",
                    sort_order=n,
                )
            )
        await s.commit()


if __name__ == "__main__":
    asyncio.run(main(Path(sys.argv[1]) if len(sys.argv) > 1 else DEFAULT))
