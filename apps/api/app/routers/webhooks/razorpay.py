import json

from fastapi import APIRouter, Depends, Header, HTTPException, Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_session
from app.services import payments
from app.services.revalidate import revalidate

router = APIRouter(tags=["webhooks"])


@router.post("/webhooks/razorpay")
async def razorpay_webhook(
    request: Request,
    x_razorpay_signature: str | None = Header(default=None),
    session: AsyncSession = Depends(get_session),
) -> dict[str, str]:
    body = await request.body()  # raw bytes: the signature is over the exact payload
    if not payments.verify_webhook_signature(body, x_razorpay_signature):
        raise HTTPException(400, "Invalid signature")
    try:
        event = json.loads(body)
    except ValueError as e:
        raise HTTPException(400, "Invalid JSON") from e
    outcome = await payments.handle_webhook_event(session, event)
    await session.commit()
    if outcome in ("confirmed", "failed", "paid_slot_lost"):
        await revalidate("classes")  # seat counts on the public site
    return {"status": outcome}
