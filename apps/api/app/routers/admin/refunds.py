"""Refunds (owner only).

Razorpay payments are refunded through the Razorpay API; offline payments are recorded as handed
back in person. Amounts are integer paise and can never exceed what was paid.
"""

import uuid

import httpx
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import Booking, Payment, Refund, User
from app.db.session import get_session
from app.routers.admin.bookings import BookingDetail, _detail
from app.routers.admin.common import audit
from app.routers.deps import owner_only
from app.services import payments
from app.services.booking_admin import _append_note
from app.services.notify import triggers

router = APIRouter(prefix="/admin/bookings", tags=["admin-refunds"])


class RefundIn(BaseModel):
    payment_id: uuid.UUID
    amount_paise: int = Field(gt=0, le=100_000_000)
    reason: str | None = Field(default=None, max_length=300)


@router.post("/{booking_id}/refunds", response_model=BookingDetail, status_code=201)
async def refund_payment(
    booking_id: uuid.UUID,
    body: RefundIn,
    user: User = Depends(owner_only),
    session: AsyncSession = Depends(get_session),
):
    booking = await session.scalar(
        select(Booking).where(Booking.id == booking_id).with_for_update()
    )
    if booking is None:
        raise HTTPException(404, "Booking not found")
    payment = await session.scalar(
        select(Payment)
        .where(Payment.id == body.payment_id, Payment.booking_id == booking.id)
        .with_for_update()
    )
    if payment is None:
        raise HTTPException(404, "Payment not found on this booking")
    if payment.status not in ("paid", "partial_refund"):
        raise HTTPException(
            409, {"code": "not_refundable", "message": f"Payment is {payment.status}"}
        )
    already = int(
        await session.scalar(
            select(func.coalesce(func.sum(Refund.amount_paise), 0)).where(
                Refund.payment_id == payment.id, Refund.status != "failed"
            )
        )
        or 0
    )
    left = payment.amount_paise - already
    if body.amount_paise > left:
        raise HTTPException(
            422,
            {
                "code": "over_refund",
                "message": f"At most {left / 100:.2f} INR can still be refunded",
            },
        )

    refund = Refund(
        payment_id=payment.id, amount_paise=body.amount_paise, reason=body.reason, status="created"
    )
    session.add(refund)
    await session.flush()
    if payment.provider == "razorpay":
        try:
            result = await payments.create_razorpay_refund(
                payment.provider_payment_id or "", body.amount_paise, str(refund.id)
            )
        except payments.PaymentConfigError as e:
            await session.rollback()
            raise HTTPException(503, "Refunds are not available right now") from e
        except httpx.HTTPError as e:
            await session.rollback()
            raise HTTPException(
                502, "Razorpay could not process the refund. Nothing was changed."
            ) from e
        refund.provider_refund_id = result.get("id")
        refund.status = "processed" if result.get("status") == "processed" else "pending"
    else:
        refund.status = "processed"  # handed back in person; nothing to call

    booking.paid_paise -= body.amount_paise
    full = already + body.amount_paise == payment.amount_paise
    payment.status = "refunded" if full else "partial_refund"
    _append_note(
        booking,
        f"REFUND {body.amount_paise / 100:.2f} INR ({payment.provider}): "
        f"{body.reason or 'no reason given'}",
    )
    audit(
        session,
        user,
        "booking.refund",
        "booking",
        booking.id,
        {
            "payment": str(payment.id),
            "amount_paise": body.amount_paise,
            "provider": payment.provider,
        },
    )
    await triggers.on_refund_issued(
        session, booking, body.amount_paise, payment.provider == "razorpay", key=str(refund.id)
    )
    await session.commit()
    return await _detail(session, booking_id)
