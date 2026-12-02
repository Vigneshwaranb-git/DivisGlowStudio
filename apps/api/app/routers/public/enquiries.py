from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.ratelimit import limiter
from app.db.models import Enquiry
from app.db.session import get_session
from app.schemas.enquiry import EnquiryIn, EnquiryOut
from app.services.captcha import verify_turnstile
from app.services.notify import triggers

router = APIRouter(tags=["public"])


@router.post("/enquiries", response_model=EnquiryOut, status_code=status.HTTP_201_CREATED)
@limiter.limit("5/minute")
async def create_enquiry(
    request: Request,
    body: EnquiryIn,
    session: AsyncSession = Depends(get_session),
) -> EnquiryOut:
    if body.website:  # honeypot tripped: pretend success, store nothing
        return EnquiryOut()
    ip = request.client.host if request.client else None
    if not await verify_turnstile(body.turnstile_token, ip):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Captcha verification failed")
    enquiry = Enquiry(
        name=body.name,
        phone=body.phone,
        email=body.email,
        service_interest=body.service_interest,
        event_date=body.event_date,
        message=body.message,
        tracking=body.tracking.for_storage() if body.tracking else None,
        status="new",
    )
    session.add(enquiry)
    await session.flush()
    await triggers.on_enquiry_created(session, enquiry)
    await session.commit()
    return EnquiryOut(id=enquiry.id)
