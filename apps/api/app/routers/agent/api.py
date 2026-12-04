"""Agent API (spec 7.3): for a voice agent and a video-ad agent. Scoped API keys, no browser session.

Send the key as `Authorization: Bearer dgs_agent_...` (or `X-API-Key`). Each endpoint needs one scope.
"""

import uuid
from datetime import UTC, date, datetime
from typing import Annotated

from fastapi import APIRouter, Depends, Header, HTTPException, Query, Request, status
from pydantic import Field
from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.ratelimit import agent_key_func, limiter
from app.db.models import ApiKey, Coupon, Media, Service
from app.db.session import get_session
from app.routers.admin.media import (
    _KEY_RE,
    IMAGE_TYPES,
    MAX_IMAGE_BYTES,
    MAX_VIDEO_BYTES,
    VIDEO_TYPES,
    CompleteIn,
    MediaOut,
    PresignIn,
    PresignOut,
)
from app.routers.admin.media import _out as media_out
from app.routers.public.catalog import load_classes, load_services
from app.schemas.booking import BookingIn, BookingOut
from app.services import agent_keys
from app.services.availability import day_slots, month_availability
from app.services.booking import BookingError, create_booking
from app.services.images import ImageRejectedError
from app.services.media_store import store_image
from app.services.notify import triggers
from app.services.revalidate import revalidate
from app.services.storage import Storage, StorageNotConfiguredError, get_storage

router = APIRouter(prefix="/agent/v1", tags=["agent"])


async def _key(
    authorization: Annotated[str | None, Header()] = None,
    x_api_key: Annotated[str | None, Header()] = None,
    session: AsyncSession = Depends(get_session),
) -> ApiKey:
    raw = x_api_key or (
        authorization[7:] if authorization and authorization[:7].lower() == "bearer " else ""
    )
    row = (
        await session.scalar(select(ApiKey).where(ApiKey.key_hash == agent_keys.hash_key(raw)))
        if raw.startswith(agent_keys.PREFIX)
        else None
    )
    if row is None or not row.is_active:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Invalid API key")
    row.last_used_at = datetime.now(UTC)
    await session.commit()
    return row


def scope(name: str):  # noqa: ANN201
    async def dep(key: ApiKey = Depends(_key)) -> ApiKey:
        if name not in key.scopes:
            raise HTTPException(status.HTTP_403_FORBIDDEN, f"This key lacks the '{name}' scope")
        return key

    return dep


@router.get("/catalogue")
@limiter.limit("60/minute", key_func=agent_key_func)
async def catalogue(
    request: Request,
    _: ApiKey = Depends(scope("catalogue:read")), session: AsyncSession = Depends(get_session)
) -> dict:
    """Compact knowledge base: services (with ids to book) and classes. Prices are in paise."""
    services = await load_services(session)
    classes = await load_classes(session)
    return {
        "currency": "INR",
        "prices_in": "paise",
        "services": [
            {
                "id": str(s.id),
                "name": s.name,
                "category": s.category,
                "summary": s.short_desc,
                "price_paise": s.base_price_paise,
                "price_label": s.price_label,
                "duration_minutes": s.duration_minutes,
                "booking_mode": s.booking_mode,  # instant | request
                "advance_percent": s.advance_percent,
                "addons": [
                    {"id": str(a.id), "name": a.name, "price_paise": a.price_paise}
                    for a in s.addons
                ],
            }
            for s in services
        ],
        "classes": [
            {
                "name": c.name,
                "summary": c.summary,
                "fee_paise": c.fee_paise,
                "duration": c.duration_text,
                "certificate": c.gives_certificate,
                "batches": [
                    {"id": str(b.id), "starts_at": b.starts_at, "seats_left": b.seats_left}
                    for b in c.batches
                ],
            }
            for c in classes
        ],
    }


@router.get("/availability")
@limiter.limit("60/minute", key_func=agent_key_func)
async def availability(
    request: Request,
    service_id: uuid.UUID,
    month: str | None = Query(default=None, pattern=r"^\d{4}-(0[1-9]|1[0-2])$"),
    day: date | None = None,
    _: ApiKey = Depends(scope("availability:read")),
    session: AsyncSession = Depends(get_session),
) -> dict:
    svc = await session.get(Service, service_id)
    if svc is None or not svc.is_active:
        raise HTTPException(404, "Service not found")
    if day is not None:
        return {"day": day.isoformat(), "slots": await day_slots(session, svc, day)}
    if month is None:
        raise HTTPException(422, "Provide month=YYYY-MM or day=YYYY-MM-DD")
    y, m = (int(x) for x in month.split("-"))
    return {"month": month, "days": await month_availability(session, svc, y, m)}


class AgentBookingOut(BookingOut):
    payment_url: str  # open it to pay the advance; the customer is also messaged the link


@router.post("/bookings", response_model=AgentBookingOut, status_code=201)
@limiter.limit("10/minute", key_func=agent_key_func)
async def book(
    request: Request,
    body: BookingIn,
    key: ApiKey = Depends(scope("bookings:create")),
    session: AsyncSession = Depends(get_session),
) -> AgentBookingOut:
    """Create a booking for a caller. The agent must have told the caller the cancellation policy
    (`accept_policies` must be true). Uses the same rules as the website: no double booking."""
    body.source = "voice"
    body.turnstile_token = None
    try:
        booking = await create_booking(session, body)
        await triggers.on_booking_created(session, booking)  # messages the customer the next steps
        await session.commit()
    except BookingError as e:
        await session.rollback()
        raise HTTPException(e.http_status, {"code": e.code, "message": e.message}) from e
    if booking.booking_type == "class":
        await revalidate("classes")
    base = BookingOut(
        ref_code=booking.ref_code,
        status=booking.status,
        subtotal_paise=booking.subtotal_paise,
        discount_paise=booking.discount_paise,
        travel_fee_paise=booking.travel_fee_paise,
        total_paise=booking.total_paise,
        advance_paise=booking.advance_paise,
        paid_paise=booking.paid_paise,
        hold_expires_at=booking.hold_expires_at,
    )
    return AgentBookingOut(
        **base.model_dump(), payment_url=f"{get_settings().site_url}/booking/{booking.ref_code}"
    )


@router.get("/promotions")
@limiter.limit("60/minute", key_func=agent_key_func)
async def promotions(
    request: Request,
    _: ApiKey = Depends(scope("promotions:read")), session: AsyncSession = Depends(get_session)
) -> dict:
    """Current offers, featured services and upcoming class batches: input for ad generation."""
    now = datetime.now(UTC)
    coupons = await session.scalars(
        select(Coupon).where(
            Coupon.is_active.is_(True),
            or_(Coupon.valid_from.is_(None), Coupon.valid_from <= now),
            or_(Coupon.valid_to.is_(None), Coupon.valid_to >= now),
        )
    )
    offers = [
        {
            "code": c.code,
            "kind": c.kind,
            "value": c.value,  # percent, or paise when kind is flat
            "valid_to": c.valid_to,
        }
        for c in coupons
        if c.max_uses is None or c.used_count < c.max_uses
    ]
    services = [s for s in await load_services(session) if s.is_featured]
    classes = await load_classes(session)
    return {
        "offers": offers,
        "featured_services": [
            {
                "name": s.name,
                "summary": s.short_desc,
                "price_paise": s.base_price_paise,
                "cover_url": s.cover_url,
            }
            for s in services
        ],
        "upcoming_batches": [
            {
                "class": c.name,
                "starts_at": b.starts_at,
                "seats_left": b.seats_left,
                "fee_paise": b.fee_paise,
            }
            for c in classes
            for b in c.batches
            if b.seats_left > 0
        ],
    }


@router.post("/media/presign", response_model=PresignOut)
@limiter.limit("20/minute", key_func=agent_key_func)
async def media_presign(
    request: Request,
    body: PresignIn,
    _: ApiKey = Depends(scope("media:write")),
    storage: Storage = Depends(get_storage),
) -> PresignOut:
    if body.content_type in IMAGE_TYPES:
        limit, ext = MAX_IMAGE_BYTES, IMAGE_TYPES[body.content_type]
    elif body.content_type in VIDEO_TYPES:
        limit, ext = MAX_VIDEO_BYTES, VIDEO_TYPES[body.content_type]
    else:
        raise HTTPException(status.HTTP_415_UNSUPPORTED_MEDIA_TYPE, "Unsupported file type")
    if body.size > limit:
        raise HTTPException(413, "File too large")
    key = f"uploads/{uuid.uuid4()}.{ext}"
    try:
        post = storage.presign_post(key, body.content_type, limit)
    except StorageNotConfiguredError as e:
        raise HTTPException(503, "Storage is not configured") from e
    return PresignOut(key=key, upload_url=post["url"], fields=post["fields"], max_bytes=limit)


class AgentComplete(CompleteIn):
    watermark: bool = Field(default=True)


@router.post("/media/complete", response_model=MediaOut, status_code=201)
@limiter.limit("20/minute", key_func=agent_key_func)
async def media_complete(
    request: Request,
    body: AgentComplete,
    _: ApiKey = Depends(scope("media:write")),
    session: AsyncSession = Depends(get_session),
    storage: Storage = Depends(get_storage),
) -> MediaOut:
    """Register an uploaded file. It stays a DRAFT until the owner approves it in the admin."""
    if not _KEY_RE.match(body.key):
        raise HTTPException(422, "Invalid upload key")
    size = await storage.size(body.key)
    if size is None:
        raise HTTPException(404, "Upload not found")
    media: Media
    if body.key.endswith(".mp4"):
        if size > MAX_VIDEO_BYTES:
            await storage.delete(body.key)
            raise HTTPException(413, "File too large")
        media = Media(
            id=uuid.uuid4(),
            kind="video",
            storage_key=body.key,
            url=storage.public_url(body.key),
            alt_text=body.alt_text,
        )
    else:
        if size > MAX_IMAGE_BYTES:
            await storage.delete(body.key)
            raise HTTPException(413, "File too large")
        try:
            media = await store_image(
                storage,
                await storage.get(body.key),
                watermark=body.watermark,
                alt_text=body.alt_text,
            )
        except ImageRejectedError as e:
            await storage.delete(body.key)
            raise HTTPException(422, str(e)) from e
        await storage.delete(body.key)
    media.status = "draft"
    session.add(media)
    await session.commit()
    return media_out(media)
