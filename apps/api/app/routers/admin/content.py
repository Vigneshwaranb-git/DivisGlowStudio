"""FAQs, reviews, gallery, coupons, enquiries and site settings.

Staff can manage FAQs, reviews, gallery and enquiries. Coupons and site settings change money and
public business details, so they are owner-only.
"""

import re
import uuid
from datetime import date, datetime
from typing import Any, Literal

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field, ValidationError, field_validator
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import (
    Booking,
    Coupon,
    Enquiry,
    Faq,
    GalleryItem,
    Media,
    Service,
    SiteSetting,
    Testimonial,
    User,
)
from app.db.session import get_session
from app.routers.admin.common import HTTP_URL_RE, audit, changes
from app.routers.deps import current_user, owner_only
from app.routers.public.content import GALLERY_CATEGORIES
from app.schemas.booking import BookingIn, CustomerIn
from app.schemas.tracking import Tracking
from app.services.booking import BookingError, create_booking
from app.services.notify import triggers
from app.services.revalidate import revalidate

router = APIRouter(prefix="/admin", tags=["admin-content"])


# --- FAQs ----------------------------------------------------------------------------------------


class FaqIn(BaseModel):
    group_name: str = Field(min_length=2, max_length=60)
    question: str = Field(min_length=3, max_length=300)
    answer_md: str = Field(min_length=1, max_length=5000)
    sort_order: int = Field(default=0, ge=0, le=10000)
    is_published: bool = True


class FaqOut(FaqIn):
    id: uuid.UUID


@router.get("/faqs", response_model=list[FaqOut])
async def list_faqs(_: User = Depends(current_user), session: AsyncSession = Depends(get_session)):
    rows = await session.scalars(select(Faq).order_by(Faq.group_name, Faq.sort_order))
    return [FaqOut(id=f.id, **{k: getattr(f, k) for k in FaqIn.model_fields}) for f in rows]


@router.post("/faqs", response_model=FaqOut, status_code=201)
async def create_faq(
    body: FaqIn, user: User = Depends(current_user), session: AsyncSession = Depends(get_session)
):
    f = Faq(**body.model_dump())
    session.add(f)
    await session.flush()
    audit(session, user, "faq.create", "faq", f.id, {"question": f.question})
    await session.commit()
    await revalidate("faqs")
    return FaqOut(id=f.id, **body.model_dump())


@router.put("/faqs/{faq_id}", response_model=FaqOut)
async def update_faq(
    faq_id: uuid.UUID,
    body: FaqIn,
    user: User = Depends(current_user),
    session: AsyncSession = Depends(get_session),
):
    f = await session.get(Faq, faq_id)
    if f is None:
        raise HTTPException(404, "FAQ not found")
    audit(session, user, "faq.update", "faq", f.id, changes(body.model_dump(), f))
    for k, v in body.model_dump().items():
        setattr(f, k, v)
    await session.commit()
    await revalidate("faqs")
    return FaqOut(id=f.id, **body.model_dump())


@router.delete("/faqs/{faq_id}", status_code=204)
async def delete_faq(
    faq_id: uuid.UUID,
    user: User = Depends(current_user),
    session: AsyncSession = Depends(get_session),
) -> None:
    f = await session.get(Faq, faq_id)
    if f is None:
        raise HTTPException(404, "FAQ not found")
    audit(session, user, "faq.delete", "faq", f.id, {"question": f.question})
    await session.delete(f)
    await session.commit()
    await revalidate("faqs")


# --- reviews -------------------------------------------------------------------------------------


class ReviewIn(BaseModel):
    customer_name: str = Field(min_length=2, max_length=160)
    rating: int = Field(ge=1, le=5)
    body: str = Field(min_length=3, max_length=3000)
    service_id: uuid.UUID | None = None
    media_id: uuid.UUID | None = None
    source: str | None = Field(default=None, max_length=40)
    is_published: bool = False  # nothing goes live until approved
    sort_order: int = Field(default=0, ge=0, le=10000)


class ReviewOut(ReviewIn):
    id: uuid.UUID


async def _check_refs(
    session: AsyncSession, service_id: uuid.UUID | None, media_id: uuid.UUID | None
) -> None:
    if service_id and not await session.get(Service, service_id):
        raise HTTPException(422, "Unknown service")
    if media_id and not await session.get(Media, media_id):
        raise HTTPException(422, "Unknown media")


@router.get("/reviews", response_model=list[ReviewOut])
async def list_reviews(
    _: User = Depends(current_user), session: AsyncSession = Depends(get_session)
):
    rows = await session.scalars(
        select(Testimonial).order_by(Testimonial.is_published, Testimonial.created_at.desc())
    )
    return [ReviewOut(id=t.id, **{k: getattr(t, k) for k in ReviewIn.model_fields}) for t in rows]


@router.post("/reviews", response_model=ReviewOut, status_code=201)
async def create_review(
    body: ReviewIn, user: User = Depends(current_user), session: AsyncSession = Depends(get_session)
):
    await _check_refs(session, body.service_id, body.media_id)
    t = Testimonial(**body.model_dump())
    session.add(t)
    await session.flush()
    audit(session, user, "review.create", "testimonial", t.id, {"published": t.is_published})
    await session.commit()
    await revalidate("testimonials")
    return ReviewOut(id=t.id, **body.model_dump())


@router.put("/reviews/{review_id}", response_model=ReviewOut)
async def update_review(
    review_id: uuid.UUID,
    body: ReviewIn,
    user: User = Depends(current_user),
    session: AsyncSession = Depends(get_session),
):
    t = await session.get(Testimonial, review_id)
    if t is None:
        raise HTTPException(404, "Review not found")
    await _check_refs(session, body.service_id, body.media_id)
    audit(session, user, "review.update", "testimonial", t.id, changes(body.model_dump(), t))
    for k, v in body.model_dump().items():
        setattr(t, k, v)
    await session.commit()
    await revalidate("testimonials")
    return ReviewOut(id=t.id, **body.model_dump())


@router.delete("/reviews/{review_id}", status_code=204)
async def delete_review(
    review_id: uuid.UUID,
    user: User = Depends(current_user),
    session: AsyncSession = Depends(get_session),
) -> None:
    t = await session.get(Testimonial, review_id)
    if t is None:
        raise HTTPException(404, "Review not found")
    audit(session, user, "review.delete", "testimonial", t.id, None)
    await session.delete(t)
    await session.commit()
    await revalidate("testimonials")


# --- gallery -------------------------------------------------------------------------------------


class GalleryIn(BaseModel):
    media_id: uuid.UUID
    category: Literal[*GALLERY_CATEGORIES]  # type: ignore[valid-type]
    caption: str | None = Field(default=None, max_length=300)
    look_name: str | None = Field(default=None, max_length=160)
    before_media_id: uuid.UUID | None = None
    is_featured: bool = False
    sort_order: int = Field(default=0, ge=0, le=100000)
    is_published: bool = True


class GalleryOut(GalleryIn):
    id: uuid.UUID
    url: str | None
    before_url: str | None


async def _gallery_out(session: AsyncSession, g: GalleryItem) -> GalleryOut:
    m = await session.get(Media, g.media_id)
    bm = await session.get(Media, g.before_media_id) if g.before_media_id else None
    return GalleryOut(
        id=g.id,
        url=m.url if m else None,
        before_url=bm.url if bm else None,
        **{k: getattr(g, k) for k in GalleryIn.model_fields},
    )


@router.get("/gallery", response_model=list[GalleryOut])
async def list_gallery(
    _: User = Depends(current_user), session: AsyncSession = Depends(get_session)
):
    rows = await session.scalars(
        select(GalleryItem).order_by(GalleryItem.sort_order, GalleryItem.created_at.desc())
    )
    return [await _gallery_out(session, g) for g in rows]


async def _check_gallery_media(session: AsyncSession, body: GalleryIn) -> None:
    for mid in (body.media_id, body.before_media_id):
        if mid and not await session.get(Media, mid):
            raise HTTPException(422, "Image not found in the media library")


@router.post("/gallery", response_model=GalleryOut, status_code=201)
async def create_gallery_item(
    body: GalleryIn,
    user: User = Depends(current_user),
    session: AsyncSession = Depends(get_session),
):
    await _check_gallery_media(session, body)
    g = GalleryItem(**body.model_dump())
    session.add(g)
    await session.flush()
    audit(session, user, "gallery.create", "gallery_item", g.id, {"category": g.category})
    await session.commit()
    await revalidate("gallery")
    return await _gallery_out(session, g)


class GalleryBulkIn(BaseModel):
    category: Literal[*GALLERY_CATEGORIES]  # type: ignore[valid-type]
    media_ids: list[uuid.UUID] = Field(min_length=1, max_length=50)
    is_published: bool = True


@router.post("/gallery/bulk", response_model=list[GalleryOut], status_code=201)
async def create_gallery_items_bulk(
    body: GalleryBulkIn,
    user: User = Depends(current_user),
    session: AsyncSession = Depends(get_session),
):
    """Add many uploaded photos at once, after the current last item, in the order given."""
    if len(set(body.media_ids)) != len(body.media_ids):
        raise HTTPException(422, "The same image is listed twice")
    for mid in body.media_ids:
        if not await session.get(Media, mid):
            raise HTTPException(422, "Image not found in the media library")
    last = await session.scalar(select(func.coalesce(func.max(GalleryItem.sort_order), 0)))
    created = []
    for i, mid in enumerate(body.media_ids, start=1):
        g = GalleryItem(
            media_id=mid,
            category=body.category,
            sort_order=int(last or 0) + i * 10,
            is_published=body.is_published,
        )
        session.add(g)
        created.append(g)
    await session.flush()
    audit(session, user, "gallery.bulk_create", "gallery_item", None, {"count": len(created)})
    await session.commit()
    await revalidate("gallery")
    return [await _gallery_out(session, g) for g in created]


@router.put("/gallery/{item_id}", response_model=GalleryOut)
async def update_gallery_item(
    item_id: uuid.UUID,
    body: GalleryIn,
    user: User = Depends(current_user),
    session: AsyncSession = Depends(get_session),
):
    g = await session.get(GalleryItem, item_id)
    if g is None:
        raise HTTPException(404, "Gallery item not found")
    await _check_gallery_media(session, body)
    audit(session, user, "gallery.update", "gallery_item", g.id, changes(body.model_dump(), g))
    for k, v in body.model_dump().items():
        setattr(g, k, v)
    await session.commit()
    await revalidate("gallery")
    return await _gallery_out(session, g)


@router.delete("/gallery/{item_id}", status_code=204)
async def delete_gallery_item(
    item_id: uuid.UUID,
    user: User = Depends(current_user),
    session: AsyncSession = Depends(get_session),
) -> None:
    g = await session.get(GalleryItem, item_id)
    if g is None:
        raise HTTPException(404, "Gallery item not found")
    audit(session, user, "gallery.delete", "gallery_item", g.id, None)
    await session.delete(g)
    await session.commit()
    await revalidate("gallery")


class ReorderIn(BaseModel):
    ids: list[uuid.UUID] = Field(min_length=1, max_length=500)


@router.post("/gallery/reorder", status_code=204)
async def reorder_gallery(
    body: ReorderIn,
    user: User = Depends(current_user),
    session: AsyncSession = Depends(get_session),
) -> None:
    items = {
        g.id: g
        for g in await session.scalars(select(GalleryItem).where(GalleryItem.id.in_(body.ids)))
    }
    if len(items) != len(set(body.ids)):
        raise HTTPException(422, "Unknown gallery item in the list")
    for position, gid in enumerate(body.ids):
        items[gid].sort_order = position
    audit(session, user, "gallery.reorder", "gallery_item", None, {"count": len(body.ids)})
    await session.commit()
    await revalidate("gallery")


# --- coupons (owner) -----------------------------------------------------------------------------


class CouponIn(BaseModel):
    code: str = Field(min_length=3, max_length=40)
    kind: Literal["percent", "flat"]
    value: int = Field(gt=0, le=100_000_000)
    valid_from: datetime | None = None
    valid_to: datetime | None = None
    max_uses: int | None = Field(default=None, ge=1, le=1_000_000)
    service_ids: list[uuid.UUID] | None = None  # None = applies to everything
    is_active: bool = True

    @field_validator("code")
    @classmethod
    def clean_code(cls, v: str) -> str:
        v = v.strip().upper()
        if not re.fullmatch(r"[A-Z0-9_-]{3,40}", v):
            raise ValueError("Use letters, numbers, - and _ only")
        return v


class CouponOut(CouponIn):
    id: uuid.UUID
    used_count: int
    category: str = "coupon"
    note: str | None = None


def _coupon_out(c: Coupon) -> CouponOut:
    ids = (c.applies_to or {}).get("service_ids")
    return CouponOut(
        id=c.id,
        used_count=c.used_count,
        code=c.code,
        kind=c.kind,
        value=c.value,
        valid_from=c.valid_from,
        valid_to=c.valid_to,
        max_uses=c.max_uses,
        service_ids=[uuid.UUID(i) for i in ids] if ids else None,
        is_active=c.is_active,
        category=c.category,
        note=c.note,
    )


def _coupon_checks(body: CouponIn) -> None:
    if body.kind == "percent" and body.value > 100:
        raise HTTPException(422, "A percentage discount can't exceed 100")
    if body.valid_from and body.valid_to and body.valid_to <= body.valid_from:
        raise HTTPException(422, "valid_to must be after valid_from")


@router.get("/coupons", response_model=list[CouponOut])
async def list_coupons(_: User = Depends(owner_only), session: AsyncSession = Depends(get_session)):
    return [
        _coupon_out(c)
        for c in await session.scalars(select(Coupon).order_by(Coupon.created_at.desc()))
    ]


@router.post("/coupons", response_model=CouponOut, status_code=201)
async def create_coupon(
    body: CouponIn, user: User = Depends(owner_only), session: AsyncSession = Depends(get_session)
):
    _coupon_checks(body)
    data = body.model_dump(exclude={"service_ids"})
    c = Coupon(
        **data,
        applies_to={"service_ids": [str(i) for i in body.service_ids]}
        if body.service_ids
        else None,
    )
    session.add(c)
    try:
        await session.flush()
    except IntegrityError as e:
        await session.rollback()
        raise HTTPException(409, "That coupon code already exists") from e
    audit(session, user, "coupon.create", "coupon", c.id, {"code": c.code})
    await session.commit()
    return _coupon_out(c)


@router.put("/coupons/{coupon_id}", response_model=CouponOut)
async def update_coupon(
    coupon_id: uuid.UUID,
    body: CouponIn,
    user: User = Depends(owner_only),
    session: AsyncSession = Depends(get_session),
):
    c = await session.get(Coupon, coupon_id)
    if c is None:
        raise HTTPException(404, "Coupon not found")
    _coupon_checks(body)
    if body.max_uses is not None and body.max_uses < c.used_count:
        raise HTTPException(409, f"Already used {c.used_count} times; max uses can't be lower")
    audit(
        session,
        user,
        "coupon.update",
        "coupon",
        c.id,
        changes(body.model_dump(exclude={"service_ids"}), c),
    )
    for k, v in body.model_dump(exclude={"service_ids"}).items():
        setattr(c, k, v)
    c.applies_to = {"service_ids": [str(i) for i in body.service_ids]} if body.service_ids else None
    try:
        await session.commit()
    except IntegrityError as e:
        await session.rollback()
        raise HTTPException(409, "That coupon code already exists") from e
    return _coupon_out(c)


@router.delete("/coupons/{coupon_id}", status_code=204)
async def delete_coupon(
    coupon_id: uuid.UUID,
    user: User = Depends(owner_only),
    session: AsyncSession = Depends(get_session),
) -> None:
    c = await session.get(Coupon, coupon_id)
    if c is None:
        raise HTTPException(404, "Coupon not found")
    if c.used_count or await session.scalar(
        select(func.count()).select_from(Booking).where(Booking.coupon_id == c.id)
    ):
        raise HTTPException(409, "This coupon has been used. Deactivate it instead.")
    audit(session, user, "coupon.delete", "coupon", c.id, {"code": c.code})
    await session.delete(c)
    await session.commit()


# --- enquiries -----------------------------------------------------------------------------------


class EnquiryOut(BaseModel):
    id: uuid.UUID
    name: str
    phone: str
    email: str | None
    service_interest: str | None
    event_date: Any
    message: str | None
    status: str
    booking_id: uuid.UUID | None
    created_at: datetime


class EnquiryPatch(BaseModel):
    status: Literal["new", "contacted", "converted", "closed"]
    booking_id: uuid.UUID | None = None


@router.get("/enquiries", response_model=list[EnquiryOut])
async def list_enquiries(
    status: Literal["new", "contacted", "converted", "closed"] | None = None,
    limit: int = Query(default=100, ge=1, le=500),
    _: User = Depends(current_user),
    session: AsyncSession = Depends(get_session),
):
    q = select(Enquiry).order_by(Enquiry.created_at.desc()).limit(limit)
    if status:
        q = q.where(Enquiry.status == status)
    return [
        EnquiryOut(
            id=e.id,
            name=e.name,
            phone=e.phone,
            email=e.email,
            service_interest=e.service_interest,
            event_date=e.event_date,
            message=e.message,
            status=e.status,
            booking_id=e.booking_id,
            created_at=e.created_at,
        )
        for e in await session.scalars(q)
    ]


class EnquiryConvertIn(BaseModel):
    booking_type: Literal["service", "class"]
    service_id: uuid.UUID | None = None
    class_batch_id: uuid.UUID | None = None
    event_date: date | None = None
    start_at: datetime | None = None
    notes: str | None = Field(default=None, max_length=1000)


@router.post("/enquiries/{enquiry_id}/convert", status_code=201)
async def convert_enquiry(
    enquiry_id: uuid.UUID,
    body: EnquiryConvertIn,
    user: User = Depends(current_user),
    session: AsyncSession = Depends(get_session),
):
    """Turn an enquiry into a booking using the normal booking rules (capacity, holds, modes)."""
    # Lock the row: two staff clicking "Create booking" at once must not make two bookings.
    e = await session.scalar(select(Enquiry).where(Enquiry.id == enquiry_id).with_for_update())
    if e is None:
        raise HTTPException(404, "Enquiry not found")
    if e.booking_id:
        raise HTTPException(409, "This enquiry already has a booking")
    tracking = Tracking.lenient(e.tracking)
    try:
        data = BookingIn(
            booking_type=body.booking_type,
            service_id=body.service_id,
            class_batch_id=body.class_batch_id,
            event_date=body.event_date,
            start_at=body.start_at,
            customer=CustomerIn(name=e.name, phone=e.phone, email=e.email, whatsapp_opt_in=False),
            notes=body.notes or (e.message or "")[:1000] or None,
            source=None if tracking and tracking.source_label() else "enquiry",
            tracking=e.tracking if isinstance(e.tracking, dict) else None,  # the schema cleans it
            accept_policies=True,  # the studio books on the customer's behalf
        )
    except ValidationError as err:
        detail = [{"loc": list(x["loc"]), "msg": x["msg"]} for x in err.errors()]
        raise HTTPException(422, detail) from err
    try:
        booking = await create_booking(session, data)
        await triggers.on_booking_created(session, booking)
        e.status, e.booking_id = "converted", booking.id
        audit(session, user, "enquiry.convert", "enquiry", e.id, {"booking": booking.ref_code})
        await session.commit()
    except BookingError as err:
        await session.rollback()
        raise HTTPException(err.http_status, {"code": err.code, "message": err.message}) from err
    if booking.booking_type == "class":
        await revalidate("classes")
    return {"booking_id": str(booking.id), "ref_code": booking.ref_code, "status": booking.status}


@router.patch("/enquiries/{enquiry_id}", response_model=EnquiryOut)
async def update_enquiry(
    enquiry_id: uuid.UUID,
    body: EnquiryPatch,
    user: User = Depends(current_user),
    session: AsyncSession = Depends(get_session),
):
    e = await session.get(Enquiry, enquiry_id)
    if e is None:
        raise HTTPException(404, "Enquiry not found")
    if body.booking_id and not await session.get(Booking, body.booking_id):
        raise HTTPException(422, "Unknown booking")
    audit(session, user, "enquiry.update", "enquiry", e.id, {"from": e.status, "to": body.status})
    e.status, e.booking_id = body.status, body.booking_id or e.booking_id
    await session.commit()
    return EnquiryOut(
        id=e.id,
        name=e.name,
        phone=e.phone,
        email=e.email,
        service_interest=e.service_interest,
        event_date=e.event_date,
        message=e.message,
        status=e.status,
        booking_id=e.booking_id,
        created_at=e.created_at,
    )


# --- site settings (owner) -----------------------------------------------------------------------

_PHONE = re.compile(r"^\+?[0-9 ()-]{7,20}$")
_TIME = re.compile(r"^([01]\d|2[0-3]):[0-5]\d$")


def _safe_url(v: str | None, allow_path: bool = False) -> str | None:
    if v is None or v == "":
        return None
    if HTTP_URL_RE.match(v) or (allow_path and v.startswith("/") and not v.startswith("//")):
        return v
    raise ValueError(
        "Must be an http(s) link" + (" or a /path" if allow_path else "")
    )  # blocks javascript:


class Address(BaseModel):
    street: str | None = Field(default=None, max_length=200)
    locality: str | None = Field(default=None, max_length=100)
    region: str | None = Field(default=None, max_length=100)
    postal_code: str | None = Field(default=None, max_length=12)


class Geo(BaseModel):
    lat: float = Field(ge=-90, le=90)
    lng: float = Field(ge=-180, le=180)


class Social(BaseModel):
    instagram: str | None = Field(default=None, pattern=r"^@?[A-Za-z0-9._]{1,30}$")
    facebook: str | None = None
    youtube: str | None = None
    google_reviews: str | None = None

    @field_validator("facebook", "youtube", "google_reviews")
    @classmethod
    def urls(cls, v: str | None) -> str | None:
        return _safe_url(v)


class Business(BaseModel):
    phone: str | None = None
    whatsapp: str | None = None
    email: str | None = Field(default=None, max_length=255, pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
    address: Address | None = None
    geo: Geo | None = None
    map_url: str | None = None
    price_range: str | None = Field(default=None, max_length=20)
    social: Social | None = None

    @field_validator("phone", "whatsapp")
    @classmethod
    def phone_ok(cls, v: str | None) -> str | None:
        if v and not _PHONE.match(v):
            raise ValueError("Enter a valid phone number")
        return v

    @field_validator("map_url")
    @classmethod
    def map_url_ok(cls, v: str | None) -> str | None:
        return _safe_url(v)


class HourRule(BaseModel):
    days: str = Field(min_length=3, max_length=30)
    opens: str
    closes: str

    @field_validator("opens", "closes")
    @classmethod
    def hhmm(cls, v: str) -> str:
        if not _TIME.match(v):
            raise ValueError("Use 24-hour HH:MM")
        return v


class Stat(BaseModel):
    label: str = Field(min_length=2, max_length=40)
    value: str = Field(min_length=1, max_length=20)


class Announcement(BaseModel):
    text: str = Field(min_length=1, max_length=160)
    href: str | None = None

    @field_validator("href")
    @classmethod
    def href_ok(cls, v: str | None) -> str | None:
        return _safe_url(v, allow_path=True)


class Hero(BaseModel):
    headline: str | None = Field(default=None, max_length=120)
    subheadline: str | None = Field(default=None, max_length=200)
    video_url: str | None = None
    poster_url: str | None = None

    @field_validator("video_url", "poster_url")
    @classmethod
    def urls(cls, v: str | None) -> str | None:
        return _safe_url(v, allow_path=True)


class Referral(BaseModel):
    """Referral programme: friend discount and referrer thank-you credit. Unset = off."""

    friend_percent: int = Field(ge=1, le=90)
    reward_paise: int = Field(gt=0, le=10_000_000)


SETTING_MODELS: dict[str, Any] = {
    "referral": Referral,
    "business": Business,
    "hero": Hero,
    "announcement": Announcement,
    "hours": list[HourRule],
    "stats": list[Stat],
    "advance_percent_default": int,
}


class SettingIn(BaseModel):
    value: Any


@router.get("/settings")
async def get_settings_map(
    _: User = Depends(owner_only), session: AsyncSession = Depends(get_session)
):
    rows = await session.scalars(select(SiteSetting).where(SiteSetting.key.in_(SETTING_MODELS)))
    return {s.key: s.value for s in rows}


@router.put("/settings/{key}")
async def put_setting(
    key: str,
    body: SettingIn,
    user: User = Depends(owner_only),
    session: AsyncSession = Depends(get_session),
):
    model = SETTING_MODELS.get(key)
    if model is None:
        raise HTTPException(404, "Unknown setting")
    from pydantic import TypeAdapter, ValidationError

    try:
        value = TypeAdapter(model).validate_python(body.value)
    except ValidationError as e:
        raise HTTPException(
            422, [{"loc": list(x["loc"]), "msg": x["msg"]} for x in e.errors()]
        ) from e
    if key == "advance_percent_default" and not 1 <= value <= 100:
        raise HTTPException(422, "Must be between 1 and 100")
    if key == "stats" and len(value) > 6:
        raise HTTPException(422, "At most 6 stats")
    dumped = (
        [v.model_dump(exclude_none=True) for v in value]
        if isinstance(value, list)
        else value.model_dump(exclude_none=True)
        if hasattr(value, "model_dump")
        else value
    )
    row = await session.get(SiteSetting, key)
    audit(session, user, "setting.update", "site_setting", None, {"key": key})
    if row is None:
        session.add(SiteSetting(key=key, value=dumped))
    else:
        row.value = dumped
    await session.commit()
    await revalidate("settings")
    return {"key": key, "value": dumped}
