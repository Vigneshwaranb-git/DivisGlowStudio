"""Gift vouchers (owner): sold in person, redeemed at booking like a one-use coupon."""

import uuid
from datetime import UTC, datetime, timedelta

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import Coupon, User
from app.db.session import get_session
from app.routers.admin.common import audit
from app.routers.deps import owner_only
from app.services import referrals

router = APIRouter(prefix="/admin", tags=["admin-vouchers"])


class VoucherIn(BaseModel):
    amount_paise: int = Field(gt=0, le=10_000_000)
    recipient_name: str | None = Field(default=None, max_length=100)
    valid_days: int = Field(default=referrals.VOUCHER_DAYS, ge=1, le=1095)


class VoucherOut(BaseModel):
    id: uuid.UUID
    code: str
    amount_paise: int
    valid_to: datetime


@router.post("/vouchers", response_model=VoucherOut, status_code=201)
async def create_voucher(
    body: VoucherIn, user: User = Depends(owner_only), session: AsyncSession = Depends(get_session)
) -> VoucherOut:
    c = Coupon(
        code=referrals.random_code("GIFT", 8),
        kind="flat",
        value=body.amount_paise,
        max_uses=1,
        valid_to=datetime.now(UTC) + timedelta(days=body.valid_days),
        category="voucher",
        note=f"Gift voucher for {body.recipient_name}" if body.recipient_name else "Gift voucher",
    )
    session.add(c)
    await session.flush()
    audit(session, user, "voucher.create", "coupon", c.id, {"amount_paise": body.amount_paise})
    await session.commit()
    assert c.valid_to is not None
    return VoucherOut(id=c.id, code=c.code, amount_paise=c.value, valid_to=c.valid_to)
