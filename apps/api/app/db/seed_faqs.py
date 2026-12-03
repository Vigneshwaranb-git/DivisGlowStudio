"""Starter FAQs. Idempotent; safe to run in production. Usage: python -m app.db.seed_faqs  (also run by app.db.seed)

PUBLISHED: answers that describe how the website itself works (checked against the code: Razorpay payments, the
10-minute hold, the booking status page, consent-based analytics). No prices, timings or promises about the studio.
DRAFTS (unpublished): the questions every bride asks, with a `[TBD: ...]` answer for the owner to complete in the
admin (FAQs screen). Publishing is blocked by the launch check while a published answer still contains `[TBD`.
"""

import asyncio

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import Faq
from app.db.session import SessionLocal

PUBLISHED: list[tuple[str, str, str]] = [
    (
        "Booking",
        "How do I book online?",
        "Choose a service or class on the Book page, pick a date (and a time where it applies), enter your details and "
        "review the summary. Some services are confirmed as soon as you pay the advance. Others, such as bridal dates, "
        "are sent to the studio as a request: we check availability and share a payment link, so you pay nothing until "
        "we confirm. The review step tells you which one applies.",
    ),
    (
        "Booking",
        "How long is my date held while I pay?",
        "When you start paying, your date or class seat is held for 10 minutes. If payment is not completed in that "
        "time the hold is released so someone else can book it. If the studio approves a request, you get a longer "
        "window to pay, and your booking page shows the deadline.",
    ),
    (
        "Booking",
        "How can I check my booking?",
        "Open the link in your confirmation message, or go to your booking page with your reference (it starts with "
        "DGS-) and the mobile number you booked with.",
    ),
    (
        "Booking",
        "Will I get a confirmation, and can I add it to my calendar?",
        "Yes. When your booking is confirmed we send the details by email, and by WhatsApp if you agreed to WhatsApp "
        "updates while booking. The confirmation includes a calendar file you can add to your phone, and we send "
        "reminders before your date.",
    ),
    (
        "Booking",
        "How do I change or cancel a booking?",
        "Please contact us as soon as possible using the phone, WhatsApp or email on our Contact page. Refunds depend "
        "on how early you tell us: see our Cancellation & Refund Policy.",
    ),
    (
        "Payments",
        "How do I pay, and is it safe?",
        "Payments are processed by Razorpay, a licensed payment gateway. You can pay with the methods Razorpay "
        "offers, which usually include UPI, cards and net banking. Your card or UPI details go directly to Razorpay: "
        "we never see or store them.",
    ),
    (
        "Payments",
        "Do I pay the full amount when I book?",
        "For services you pay an advance when you book; the advance amount is shown on the review step before you "
        "pay, and the rest is paid to the studio. For classes the fee is paid when you enrol.",
    ),
    (
        "Payments",
        "I paid, but my booking still shows as waiting. What should I do?",
        "Confirmation normally arrives within a minute of payment. Wait a few minutes and refresh your booking page. "
        "If it still shows as waiting, contact us with your booking reference and we will sort it out.",
    ),
    (
        "Classes",
        "How do I enrol in a class?",
        "Open Classes, choose a batch that still has seats and enrol online. Seats are limited and are held for 10 "
        "minutes while you pay; your seat is confirmed once the payment succeeds.",
    ),
    (
        "Privacy",
        "How do you use my details?",
        "We use your name, phone number and email only to handle your booking or enquiry and to contact you about it. "
        "We use analytics and advertising cookies only if you accept them. Our Privacy Policy explains this in full, "
        "including how to ask us to correct or delete your data.",
    ),
]

TBD = "[TBD: owner to write this answer in the admin, then publish]"
DRAFTS: list[tuple[str, str]] = [
    ("Bridal", "How much does bridal makeup cost?"),
    ("Bridal", "How far in advance should I book my wedding date?"),
    ("Bridal", "Do you travel to my venue, and is there a travel charge?"),
    ("Bridal", "How long does bridal makeup take?"),
    ("Bridal", "Do you offer a trial, and what does it include?"),
    ("Bridal", "Which products do you use?"),
    ("Bridal", "Can you also do hairstyling and saree draping with the makeup?"),
    ("Classes", "What will I learn in the saree pleating class, and what should I bring?"),
    ("Classes", "Do I get a certificate after the class?"),
]


async def seed_faqs(s: AsyncSession) -> int:
    """Insert any missing starter FAQ (matched by question). Never edits or removes an existing one."""
    existing = set(await s.scalars(select(Faq.question)))
    added = 0
    for n, (group, question, answer) in enumerate(PUBLISHED):
        if question not in existing:
            s.add(
                Faq(
                    group_name=group,
                    question=question,
                    answer_md=answer,
                    sort_order=n,
                    is_published=True,
                )
            )
            added += 1
    for n, (group, question) in enumerate(DRAFTS, start=100):
        if question not in existing:
            s.add(
                Faq(
                    group_name=group,
                    question=question,
                    answer_md=TBD,
                    sort_order=n,
                    is_published=False,
                )
            )
            added += 1
    return added


async def main() -> None:
    async with SessionLocal() as s:
        added = await seed_faqs(s)
        await s.commit()
    print(f"Starter FAQs: {added} added")


if __name__ == "__main__":
    asyncio.run(main())
