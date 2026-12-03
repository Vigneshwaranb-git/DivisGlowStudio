"""Starter FAQs: idempotent, factual ones published, owner-dependent ones left as drafts."""

from sqlalchemy import select

from app.db.check_launch import find_unfinished_faqs
from app.db.models import Faq
from app.db.seed_faqs import DRAFTS, PUBLISHED, seed_faqs


async def test_seed_is_idempotent_and_never_overwrites_an_edited_answer(db):
    async with db() as s:
        assert await seed_faqs(s) == len(PUBLISHED) + len(DRAFTS)
        await s.commit()
    async with db() as s:
        row = await s.scalar(select(Faq).where(Faq.question == PUBLISHED[0][1]))
        row.answer_md = "The owner's own wording."
        await s.commit()
    async with db() as s:
        assert await seed_faqs(s) == 0
        await s.commit()
    async with db() as s:
        assert (
            await s.scalar(select(Faq).where(Faq.question == PUBLISHED[0][1]))
        ).answer_md == "The owner's own wording."
        assert len(list(await s.scalars(select(Faq)))) == len(PUBLISHED) + len(DRAFTS)


async def test_only_finished_answers_are_published_and_drafts_are_hidden(db, client):
    async with db() as s:
        await seed_faqs(s)
        await s.commit()
    shown = (await client.get("/api/v1/faqs")).json()
    assert len(shown) == len(PUBLISHED)
    assert not any("[TBD" in f["answer_md"] for f in shown)
    async with db() as s:
        drafts = list(await s.scalars(select(Faq).where(Faq.is_published.is_(False))))
        assert len(drafts) == len(DRAFTS) and all("[TBD" in d.answer_md for d in drafts)
        assert (
            await find_unfinished_faqs(s) == []
        )  # drafts do not block launch; publishing one with [TBD does
        drafts[0].is_published = True
        await s.commit()
        assert await find_unfinished_faqs(s) == [drafts[0].question]


def test_published_answers_make_no_business_promises():
    text = " ".join(a for _, _, a in PUBLISHED).lower()
    for risky in ("₹", "rs.", "% off", "free ", "guarantee", "within 24 hours"):
        assert risky not in text
