"""Optional DEMO content for local development. Every record is clearly fake and marked [DEMO].

Usage: python -m app.db.seed_demo        (refuses to run when ENVIRONMENT=production)
Prices and names here are NOT real: real content comes from the studio owner via the admin.
"""

import asyncio
import os
from datetime import UTC, datetime, timedelta

from sqlalchemy import select

from app.db.models import (
    Class,
    ClassBatch,
    Faq,
    GalleryItem,
    InstagramPost,
    Location,
    Service,
    ServiceCategory,
    SiteSetting,
    Testimonial,
)
from app.db.session import SessionLocal


async def main() -> None:
    if os.environ.get("ENVIRONMENT") == "production":
        raise SystemExit("Refusing to seed demo data in production")
    async with SessionLocal() as s:
        cat = await s.scalar(select(ServiceCategory).where(ServiceCategory.slug == "bridal"))
        if cat is None:
            cat = ServiceCategory(name="Bridal", slug="bridal", sort_order=0)
            s.add(cat)
            await s.flush()
        if not await s.scalar(select(Service).where(Service.slug == "demo-bridal")):
            s.add(
                Service(
                    category_id=cat.id,
                    name="[DEMO] Bridal Package",
                    slug="demo-bridal",
                    short_desc="Demo package. Not a real offer.",
                    base_price_paise=1_000_000,
                    price_label="From",
                    booking_mode="request",
                    booking_unit="day",
                    advance_percent=30,
                    is_featured=True,
                )
            )
        if not await s.scalar(select(Service).where(Service.slug == "demo-trial")):
            # Instant-mode service (pays straight away): used by app.tools.razorpay_smoke
            s.add(
                Service(
                    category_id=cat.id,
                    name="[DEMO] Bridal Trial (instant)",
                    slug="demo-trial",
                    short_desc="Demo service for payment testing. Not a real offer.",
                    base_price_paise=50_000,
                    price_label="From",
                    booking_mode="instant",
                    booking_unit="day",
                    advance_percent=30,
                    max_per_day=5,
                )
            )
        if not await s.scalar(select(Class).where(Class.slug == "demo-pleating")):
            klass = Class(
                name="[DEMO] Saree Pleating Class",
                slug="demo-pleating",
                summary="Demo class. Not a real offer.",
                fee_paise=250_000,
                duration_text="1 day",
            )
            s.add(klass)
            await s.flush()
            start = datetime.now(UTC) + timedelta(days=21)
            s.add(
                ClassBatch(
                    class_id=klass.id,
                    starts_at=start,
                    ends_at=start + timedelta(hours=6),
                    capacity=8,
                    venue="[DEMO] Studio",
                )
            )
        demo_review = select(Testimonial).where(Testimonial.customer_name == "[DEMO] Client")
        if not await s.scalar(demo_review):
            s.add(
                Testimonial(
                    customer_name="[DEMO] Client",
                    rating=5,
                    body="[DEMO] Placeholder review text.",
                    is_published=True,
                )
            )
        if not await s.scalar(select(Faq).where(Faq.question == "[DEMO] Sample question?")):
            s.add(
                Faq(
                    group_name="Bridal",
                    question="[DEMO] Sample question?",
                    answer_md="[DEMO] Sample answer.",
                )
            )
        # Demo Instagram grid: hand-picked ("manual") posts reusing the sample gallery photos.
        # Needs `seed_placeholders` first (`seed-demo` runs both). Links go to the profile only.
        has_demo_posts = select(InstagramPost.id).where(InstagramPost.caption.like("[DEMO]%"))
        if not await s.scalar(has_demo_posts):
            pics = select(GalleryItem.media_id).order_by(GalleryItem.sort_order).limit(6)
            for n, media_id in enumerate((await s.scalars(pics)).all()):
                s.add(
                    InstagramPost(
                        source="manual",
                        media_type="IMAGE",
                        caption=f"[DEMO] Sample post {n + 1}",
                        permalink="https://www.instagram.com/divis_glow_studio/",
                        posted_at=datetime.now(UTC) - timedelta(days=n),
                        media_id=media_id,
                    )
                )
        # Demo contact details + stats so the contact buttons and count-up are visible locally.
        # Obviously fake numbers (all zeros). Real values are entered in the admin by the studio.
        biz = await s.get(SiteSetting, "business")
        demo_contact: dict[str, object] = {
            "phone": "+91 00000 00000",
            "whatsapp": "910000000000",
            "email": "demo@example.com",
        }
        if biz is None:
            s.add(SiteSetting(key="business", value=demo_contact))
        else:
            current = biz.value if isinstance(biz.value, dict) else {}
            biz.value = {**demo_contact, **current}  # never overrides values already entered
        if not await s.get(SiteSetting, "stats"):
            s.add(
                SiteSetting(
                    key="stats",
                    value=[
                        {"label": "[DEMO] Sample stat", "value": "1,000+"},
                        {"label": "[DEMO] Sample stat", "value": "12+"},
                        {"label": "[DEMO] Sample stat", "value": "100%"},
                    ],
                )
            )
        # Demo town pages: obviously fake copy ("[DEMO]") so they can be seen locally. The launch check
        # (python -m app.db.check_launch) FAILS while any published page still contains "[DEMO]".
        demo_locations = [
            {
                "slug": "salem",
                "town": "Salem",
                "intro": "[DEMO] Sample intro for the Salem page. The studio replaces it with its own words.",
                "body": (
                    "[DEMO] Sample copy for the Salem page. It only shows how a town page looks.\n\n"
                    "In the real page the owner describes bridal makeup for weddings in Salem: which packages "
                    "suit a morning muhurtham and which suit an evening reception, how the trial appointment "
                    "works, and how early couples should reserve their date.\n\n"
                    "The owner can also mention the studio itself, the way brides arrive for the trial, and "
                    "anything a nervous family usually asks before the big day."
                ),
                "travel_note": "[DEMO] Sample note about studio visits. Real travel details come from the owner.",
                "faqs": [{"q": "[DEMO] Can I visit the studio before booking?", "a": "[DEMO] Sample answer."}],
                "sort_order": 0,
            },
            {
                "slug": "namakkal",
                "town": "Namakkal",
                "intro": "[DEMO] Sample intro for the Namakkal page, written differently from the Salem one.",
                "body": (
                    "[DEMO] Different sample copy, this time pretending to be for Namakkal. Nothing here is "
                    "real information about the studio.\n\n"
                    "A genuine Namakkal page would talk to families travelling in for the wedding: when the "
                    "artist can arrive on the day, what to prepare the night before, and how the team plans "
                    "around a long drive.\n\n"
                    "Each town page needs its own paragraphs like these. Copying the Salem text and changing the "
                    "town name would be rejected, because search engines ignore pages that repeat each other."
                ),
                "travel_note": "[DEMO] Sample travel note. The owner enters real travel charges and availability.",
                "faqs": [],
                "sort_order": 1,
            },
        ]
        for loc in demo_locations:
            if not await s.scalar(select(Location.id).where(Location.slug == loc["slug"])):
                s.add(Location(is_published=True, **loc))
        if not await s.get(SiteSetting, "announcement"):
            s.add(SiteSetting(key="announcement", value={"text": "[DEMO] Announcement banner"}))
        await s.commit()


if __name__ == "__main__":
    asyncio.run(main())
