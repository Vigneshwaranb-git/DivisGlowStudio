"""Seed owner user + category skeleton. Usage: python -m app.db.seed

Requires SEED_OWNER_EMAIL and SEED_OWNER_PASSWORD. No prices or business details are seeded:
those are [TBD] and must come from the studio owner via the admin dashboard.
"""

import asyncio
import os

from sqlalchemy import select

from app.core.security import hash_password
from app.db.models import ServiceCategory, SiteSetting, User
from app.db.seed_faqs import seed_faqs
from app.db.session import SessionLocal

CATEGORIES = [
    ("Bridal", "bridal"),
    ("Party & Occasion", "party"),
    ("Saree Draping", "saree-draping"),
]


async def main() -> None:
    email = os.environ["SEED_OWNER_EMAIL"].lower()
    password = os.environ["SEED_OWNER_PASSWORD"]
    if len(password) < 12:
        raise SystemExit("SEED_OWNER_PASSWORD must be at least 12 characters")
    async with SessionLocal() as s:
        if not await s.scalar(select(User).where(User.email == email)):
            s.add(
                User(
                    name="Owner",
                    email=email,
                    password_hash=hash_password(password),
                    role="owner",
                )
            )
        for i, (name, slug) in enumerate(CATEGORIES):
            if not await s.scalar(select(ServiceCategory).where(ServiceCategory.slug == slug)):
                s.add(ServiceCategory(name=name, slug=slug, sort_order=i))
        # Instagram handle is known (provided by the owner). Merge, never overwrite other fields.
        business = await s.get(SiteSetting, "business")
        current = dict(business.value) if business and isinstance(business.value, dict) else {}
        social = dict(current.get("social") or {})
        social.setdefault("instagram", "divis_glow_studio")
        current["social"] = social
        if business is None:
            s.add(SiteSetting(key="business", value=current))
        else:
            business.value = current
        if not await s.get(SiteSetting, "advance_percent_default"):
            s.add(SiteSetting(key="advance_percent_default", value=30))
        await seed_faqs(s)  # starter FAQs: factual ones published, the rest drafts for the owner
        await s.commit()


if __name__ == "__main__":
    asyncio.run(main())
