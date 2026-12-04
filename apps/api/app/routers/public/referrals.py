"""Share a referral code. The code is SENT to the customer's own number/email, never shown on the page, so
nobody can learn whether someone else's phone number has booked here."""

from datetime import UTC, datetime

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel, field_validator
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.ratelimit import limiter
from app.db.models import Customer
from app.db.session import get_session
from app.schemas.enquiry import normalize_phone
from app.services import referrals
from app.services.notify.core import notify

router = APIRouter(tags=["public"])


class CodeIn(BaseModel):
    phone: str

    @field_validator("phone")
    @classmethod
    def ok(cls, v: str) -> str:
        return normalize_phone(v)


class Sent(BaseModel):
    message: str


ANSWER = "If that number has a confirmed booking with us, we have sent the code to it."


@router.post("/referrals/code", response_model=Sent, status_code=202)
@limiter.limit("5/minute")
async def my_code(
    request: Request, body: CodeIn, session: AsyncSession = Depends(get_session)
) -> Sent:
    cfg = await referrals.config(session)
    customer = await session.scalar(select(Customer).where(Customer.phone == body.phone))
    if cfg and customer and await referrals.has_completed_booking(session, customer):
        coupon = await referrals.code_for(session, customer, cfg)
        ctx = {
            "name": customer.name,
            "code": coupon.code,
            "percent": cfg["friend_percent"],
            "ref": coupon.code,
        }
        # at most one message per customer per day, so the form cannot be used to spam someone
        await notify(
            session,
            "referral_code",
            ctx,
            customer=customer,
            suffix=datetime.now(UTC).strftime("%Y-%m-%d"),
        )
        await session.commit()
    return Sent(message=ANSWER)  # the same answer whatever happened
