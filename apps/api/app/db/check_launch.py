"""Launch check: fail if any placeholder media is still in the database.

Usage: python -m app.db.check_launch      (exit code 1 = not ready to launch)
Run it against the production database before go-live, and in the release pipeline.
"""

import asyncio
import sys

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import Faq, GalleryItem, InstagramPost, Location, Media, Service, Testimonial
from app.db.session import SessionLocal


async def find_placeholders(session: AsyncSession) -> list[tuple[str, str]]:
    """(media id, where it is used) for every placeholder Media row."""
    rows = list(await session.scalars(select(Media).where(Media.is_placeholder.is_(True))))
    found: list[tuple[str, str]] = []
    for m in rows:
        uses = []
        for label, model, col in (
            ("gallery", GalleryItem, GalleryItem.media_id),
            ("gallery(before)", GalleryItem, GalleryItem.before_media_id),
            ("instagram", InstagramPost, InstagramPost.media_id),
            ("testimonial", Testimonial, Testimonial.media_id),
            ("service cover", Service, Service.cover_media_id),
        ):
            n = await session.scalar(select(func.count()).select_from(model).where(col == m.id))
            if n:
                uses.append(f"{label} x{n}")
        found.append((str(m.id), ", ".join(uses) or "unused"))
    return found


async def find_demo_locations(session: AsyncSession) -> list[str]:
    """Published location pages that still contain demo/placeholder copy."""
    rows = await session.scalars(select(Location).where(Location.is_published.is_(True)))
    return [r.slug for r in rows if "[demo]" in f"{r.intro} {r.body}".lower()]


async def find_unfinished_faqs(session: AsyncSession) -> list[str]:
    """Published FAQs whose answer still contains a [TBD] marker."""
    rows = await session.scalars(select(Faq).where(Faq.is_published.is_(True)))
    return [r.question for r in rows if "[tbd" in r.answer_md.lower()]


async def main() -> int:
    async with SessionLocal() as session:
        found = await find_placeholders(session)
        demo_pages = await find_demo_locations(session)
        tbd_faqs = await find_unfinished_faqs(session)
    if tbd_faqs:
        print(f"FAIL: {len(tbd_faqs)} published FAQ(s) still contain [TBD]: {tbd_faqs[0]!r} ...")
        return 1
    if demo_pages:
        names = ", ".join(demo_pages)
        print(f"FAIL: {len(demo_pages)} published location page(s) still have demo copy: {names}")
        return 1
    if not found:
        print("OK: no placeholder media in the database")
        return 0
    print(f"FAIL: {len(found)} placeholder media row(s) must be replaced before launch:")
    for media_id, usage in found:
        print(f"  - {media_id}: {usage}")
    return 1


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
