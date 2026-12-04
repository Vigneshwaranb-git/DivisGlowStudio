"""Share a referral code: a returning customer asks for their code by phone number."""

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, field_validator
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.ratelimit import limiter
from app.db.models import Customer
from app.db.session import get_session
from app.schemas.enquiry import normalize_phone
from app.services import referrals

router = APIRouter(tags=["public"])


class CodeIn(BaseModel):
    phone: str

    @field_validator("phone")
    @classmethod
    def ok(cls, v: str) -> str:
        return normalize_phone(v)


class CodeOut(BaseModel):
    code: str
    friend_percent: int


@router.post("/referrals/code", response_model=CodeOut)
@limiter.limit("5/minute")
async def my_code(
    request: Request, body: CodeIn, session: AsyncSession = Depends(get_session)
) -> CodeOut:
    cfg = await referrals.config(session)
    customer = await session.scalar(select(Customer).where(Customer.phone == body.phone))
    # Same answer whether referrals are off, the number is unknown, or there is no booking yet.
    if cfg is None or customer is None or not await referrals.has_completed_booking(session, customer):
        raise HTTPException(404, "No referral code available")
    coupon = await referrals.code_for(session, customer, cfg)
    await session.commit()
    return CodeOut(code=coupon.code, friend_percent=cfg["friend_percent"])
