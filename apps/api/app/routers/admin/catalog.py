"""Services, add-ons, classes and batches (owner only: these set prices and capacity)."""

import uuid
from datetime import UTC, datetime
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field, field_validator
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import (
    Booking,
    BookingAddon,
    Class,
    ClassBatch,
    Customer,
    Media,
    Service,
    ServiceAddon,
    ServiceCategory,
    User,
)
from app.db.session import get_session
from app.routers.admin.common import Slug, audit, changes
from app.routers.deps import owner_only
from app.services.occupancy import count_batch_seats, occupying
from app.services.revalidate import revalidate

router = APIRouter(prefix="/admin", tags=["admin-catalog"])


async def _check_media(session: AsyncSession, media_id: uuid.UUID | None) -> None:
    if media_id and not await session.get(Media, media_id):
        raise HTTPException(422, "Cover image not found in the media library")


async def _flush(session: AsyncSession) -> None:
    """Flush a new row, turning a duplicate slug into a clean 409 instead of a 500."""
    try:
        await session.flush()
    except IntegrityError as e:
        await session.rollback()
        raise HTTPException(409, "That slug is already in use") from e


async def _save(session: AsyncSession) -> None:
    try:
        await session.commit()
    except IntegrityError as e:
        await session.rollback()
        raise HTTPException(409, "That slug is already in use") from e


# --- services ----------------------------------------------------------------------------------


class ServiceBase(BaseModel):
    name: str = Field(min_length=2, max_length=200)
    slug: Slug
    short_desc: str | None = Field(default=None, max_length=500)
    description_md: str | None = Field(default=None, max_length=20000)
    base_price_paise: int | None = Field(default=None, ge=0, le=100_000_000)  # None = on enquiry
    price_label: str | None = Field(default=None, max_length=50)
    duration_minutes: int | None = Field(default=None, ge=5, le=1440)
    booking_mode: Literal["instant", "request"] = "request"
    booking_unit: Literal["day", "slot"] = "day"
    advance_percent: int = Field(default=30, ge=1, le=100)
    max_per_day: int = Field(default=1, ge=1, le=50)
    inclusions: list[str] = Field(default_factory=list, max_length=40)
    is_featured: bool = False
    is_active: bool = True
    sort_order: int = Field(default=0, ge=0, le=10000)
    seo_title: str | None = Field(default=None, max_length=70)
    seo_description: str | None = Field(default=None, max_length=170)
    cover_media_id: uuid.UUID | None = None


class ServiceIn(ServiceBase):
    category_id: uuid.UUID


class ServicePatch(BaseModel):
    category_id: uuid.UUID | None = None
    name: str | None = Field(default=None, min_length=2, max_length=200)
    slug: Slug | None = None
    short_desc: str | None = Field(default=None, max_length=500)
    description_md: str | None = Field(default=None, max_length=20000)
    base_price_paise: int | None = Field(default=None, ge=0, le=100_000_000)
    price_label: str | None = Field(default=None, max_length=50)
    duration_minutes: int | None = Field(default=None, ge=5, le=1440)
    booking_mode: Literal["instant", "request"] | None = None
    booking_unit: Literal["day", "slot"] | None = None
    advance_percent: int | None = Field(default=None, ge=1, le=100)
    max_per_day: int | None = Field(default=None, ge=1, le=50)
    inclusions: list[str] | None = Field(default=None, max_length=40)
    is_featured: bool | None = None
    is_active: bool | None = None
    sort_order: int | None = Field(default=None, ge=0, le=10000)
    seo_title: str | None = Field(default=None, max_length=70)
    seo_description: str | None = Field(default=None, max_length=170)
    cover_media_id: uuid.UUID | None = None


class AddonOut(BaseModel):
    id: uuid.UUID
    name: str
    price_paise: int
    is_active: bool


class ServiceOut(ServiceBase):
    id: uuid.UUID
    category_id: uuid.UUID
    addons: list[AddonOut]
    booking_count: int


class CategoryOut(BaseModel):
    id: uuid.UUID
    name: str
    slug: str


async def _service_out(session: AsyncSession, s: Service) -> ServiceOut:
    addons = await session.scalars(select(ServiceAddon).where(ServiceAddon.service_id == s.id))
    n = await session.scalar(
        select(func.count()).select_from(Booking).where(Booking.service_id == s.id)
    )
    base = {k: getattr(s, k) for k in ServiceBase.model_fields}
    base["inclusions"] = list(s.inclusions or [])
    return ServiceOut(
        **base,
        id=s.id,
        category_id=s.category_id,
        addons=[
            AddonOut(id=a.id, name=a.name, price_paise=a.price_paise, is_active=a.is_active)
            for a in addons
        ],
        booking_count=int(n or 0),
    )


@router.get("/service-categories", response_model=list[CategoryOut])
async def categories(_: User = Depends(owner_only), session: AsyncSession = Depends(get_session)):
    rows = await session.scalars(select(ServiceCategory).order_by(ServiceCategory.sort_order))
    return [CategoryOut(id=c.id, name=c.name, slug=c.slug) for c in rows]


@router.get("/services", response_model=list[ServiceOut])
async def list_services(
    _: User = Depends(owner_only), session: AsyncSession = Depends(get_session)
):
    rows = await session.scalars(select(Service).order_by(Service.sort_order, Service.name))
    return [await _service_out(session, s) for s in rows]


@router.post("/services", response_model=ServiceOut, status_code=201)
async def create_service(
    body: ServiceIn, user: User = Depends(owner_only), session: AsyncSession = Depends(get_session)
):
    if not await session.get(ServiceCategory, body.category_id):
        raise HTTPException(422, "Unknown category")
    await _check_media(session, body.cover_media_id)
    s = Service(**body.model_dump())
    session.add(s)
    await _flush(session)
    audit(session, user, "service.create", "service", s.id, {"name": s.name})
    await _save(session)
    await revalidate("services")
    return await _service_out(session, s)


@router.patch("/services/{service_id}", response_model=ServiceOut)
async def update_service(
    service_id: uuid.UUID,
    body: ServicePatch,
    user: User = Depends(owner_only),
    session: AsyncSession = Depends(get_session),
):
    s = await session.get(Service, service_id)
    if s is None:
        raise HTTPException(404, "Service not found")
    patch = body.model_dump(exclude_unset=True)
    for required in (
        "name",
        "slug",
        "category_id",
        "booking_mode",
        "booking_unit",
        "advance_percent",
        "max_per_day",
    ):
        if required in patch and patch[required] is None:
            raise HTTPException(422, f"{required} can't be empty")
    if "category_id" in patch and not await session.get(ServiceCategory, patch["category_id"]):
        raise HTTPException(422, "Unknown category")
    await _check_media(session, patch.get("cover_media_id"))
    audit(session, user, "service.update", "service", s.id, changes(patch, s))
    for k, v in patch.items():
        setattr(s, k, v)
    await _save(session)
    await revalidate("services")
    return await _service_out(session, s)


@router.delete("/services/{service_id}", status_code=204)
async def delete_service(
    service_id: uuid.UUID,
    user: User = Depends(owner_only),
    session: AsyncSession = Depends(get_session),
) -> None:
    s = await session.get(Service, service_id)
    if s is None:
        raise HTTPException(404, "Service not found")
    if await session.scalar(
        select(func.count()).select_from(Booking).where(Booking.service_id == s.id)
    ):
        raise HTTPException(409, "This service has bookings. Deactivate it instead of deleting.")
    for a in await session.scalars(select(ServiceAddon).where(ServiceAddon.service_id == s.id)):
        await session.delete(a)
    audit(session, user, "service.delete", "service", s.id, {"name": s.name})
    await session.delete(s)
    await session.commit()
    await revalidate("services")


class AddonIn(BaseModel):
    name: str = Field(min_length=2, max_length=200)
    price_paise: int = Field(ge=0, le=100_000_000)
    is_active: bool = True


@router.post("/services/{service_id}/addons", response_model=AddonOut, status_code=201)
async def add_addon(
    service_id: uuid.UUID,
    body: AddonIn,
    user: User = Depends(owner_only),
    session: AsyncSession = Depends(get_session),
):
    if not await session.get(Service, service_id):
        raise HTTPException(404, "Service not found")
    a = ServiceAddon(service_id=service_id, **body.model_dump())
    session.add(a)
    await session.flush()
    audit(
        session,
        user,
        "addon.create",
        "service_addon",
        a.id,
        {"name": a.name, "price_paise": a.price_paise},
    )
    await session.commit()
    await revalidate("services")
    return AddonOut(id=a.id, name=a.name, price_paise=a.price_paise, is_active=a.is_active)


@router.patch("/addons/{addon_id}", response_model=AddonOut)
async def update_addon(
    addon_id: uuid.UUID,
    body: AddonIn,
    user: User = Depends(owner_only),
    session: AsyncSession = Depends(get_session),
):
    a = await session.get(ServiceAddon, addon_id)
    if a is None:
        raise HTTPException(404, "Add-on not found")
    audit(session, user, "addon.update", "service_addon", a.id, changes(body.model_dump(), a))
    for k, v in body.model_dump().items():
        setattr(a, k, v)
    await session.commit()
    await revalidate("services")
    return AddonOut(id=a.id, name=a.name, price_paise=a.price_paise, is_active=a.is_active)


@router.delete("/addons/{addon_id}", status_code=204)
async def delete_addon(
    addon_id: uuid.UUID,
    user: User = Depends(owner_only),
    session: AsyncSession = Depends(get_session),
) -> None:
    a = await session.get(ServiceAddon, addon_id)
    if a is None:
        raise HTTPException(404, "Add-on not found")
    if await session.scalar(
        select(func.count()).select_from(BookingAddon).where(BookingAddon.addon_id == a.id)
    ):
        raise HTTPException(409, "This add-on was used in bookings. Deactivate it instead.")
    audit(session, user, "addon.delete", "service_addon", a.id, {"name": a.name})
    await session.delete(a)
    await session.commit()
    await revalidate("services")


# --- classes and batches -------------------------------------------------------------------------


class ClassBase(BaseModel):
    name: str = Field(min_length=2, max_length=200)
    slug: Slug
    summary: str | None = Field(default=None, max_length=500)
    description_md: str | None = Field(default=None, max_length=20000)
    syllabus: list[str] = Field(default_factory=list, max_length=60)
    duration_text: str | None = Field(default=None, max_length=100)
    what_to_bring: list[str] = Field(default_factory=list, max_length=40)
    gives_certificate: bool = False
    fee_paise: int = Field(ge=0, le=100_000_000)
    is_active: bool = True
    seo_title: str | None = Field(default=None, max_length=70)
    seo_description: str | None = Field(default=None, max_length=170)
    cover_media_id: uuid.UUID | None = None


class ClassPatch(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=200)
    slug: Slug | None = None
    summary: str | None = Field(default=None, max_length=500)
    description_md: str | None = Field(default=None, max_length=20000)
    syllabus: list[str] | None = Field(default=None, max_length=60)
    duration_text: str | None = Field(default=None, max_length=100)
    what_to_bring: list[str] | None = Field(default=None, max_length=40)
    gives_certificate: bool | None = None
    fee_paise: int | None = Field(default=None, ge=0, le=100_000_000)
    is_active: bool | None = None
    seo_title: str | None = Field(default=None, max_length=70)
    seo_description: str | None = Field(default=None, max_length=170)
    cover_media_id: uuid.UUID | None = None


class ClassOut(ClassBase):
    id: uuid.UUID
    batch_count: int


def _class_out(c: Class, batches: int) -> ClassOut:
    base = {k: getattr(c, k) for k in ClassBase.model_fields}
    base["syllabus"], base["what_to_bring"] = list(c.syllabus or []), list(c.what_to_bring or [])
    return ClassOut(**base, id=c.id, batch_count=batches)


async def _batch_count(session: AsyncSession, class_id: uuid.UUID) -> int:
    return int(
        await session.scalar(
            select(func.count()).select_from(ClassBatch).where(ClassBatch.class_id == class_id)
        )
        or 0
    )


@router.get("/classes", response_model=list[ClassOut])
async def list_classes(_: User = Depends(owner_only), session: AsyncSession = Depends(get_session)):
    return [
        _class_out(c, await _batch_count(session, c.id))
        for c in await session.scalars(select(Class).order_by(Class.name))
    ]


@router.post("/classes", response_model=ClassOut, status_code=201)
async def create_class(
    body: ClassBase, user: User = Depends(owner_only), session: AsyncSession = Depends(get_session)
):
    await _check_media(session, body.cover_media_id)
    c = Class(**body.model_dump())
    session.add(c)
    await _flush(session)
    audit(session, user, "class.create", "class", c.id, {"name": c.name})
    await _save(session)
    await revalidate("classes")
    return _class_out(c, 0)


@router.patch("/classes/{class_id}", response_model=ClassOut)
async def update_class(
    class_id: uuid.UUID,
    body: ClassPatch,
    user: User = Depends(owner_only),
    session: AsyncSession = Depends(get_session),
):
    c = await session.get(Class, class_id)
    if c is None:
        raise HTTPException(404, "Class not found")
    patch = body.model_dump(exclude_unset=True)
    for required in ("name", "slug", "fee_paise"):
        if required in patch and patch[required] is None:
            raise HTTPException(422, f"{required} can't be empty")
    await _check_media(session, patch.get("cover_media_id"))
    audit(session, user, "class.update", "class", c.id, changes(patch, c))
    for k, v in patch.items():
        setattr(c, k, v)
    await _save(session)
    await revalidate("classes")
    return _class_out(c, await _batch_count(session, c.id))


@router.delete("/classes/{class_id}", status_code=204)
async def delete_class(
    class_id: uuid.UUID,
    user: User = Depends(owner_only),
    session: AsyncSession = Depends(get_session),
) -> None:
    c = await session.get(Class, class_id)
    if c is None:
        raise HTTPException(404, "Class not found")
    if await _batch_count(session, c.id):
        raise HTTPException(409, "This class has batches. Deactivate it instead of deleting.")
    audit(session, user, "class.delete", "class", c.id, {"name": c.name})
    await session.delete(c)
    await session.commit()
    await revalidate("classes")


class BatchIn(BaseModel):
    starts_at: datetime
    ends_at: datetime
    venue: str | None = Field(default=None, max_length=300)
    capacity: int = Field(ge=1, le=500)
    fee_paise_override: int | None = Field(default=None, ge=0, le=100_000_000)

    @field_validator("starts_at", "ends_at")
    @classmethod
    def aware(cls, v: datetime) -> datetime:
        if v.tzinfo is None:
            raise ValueError("Include a timezone offset (e.g. +05:30)")
        return v


class BatchOut(BaseModel):
    id: uuid.UUID
    class_id: uuid.UUID
    starts_at: datetime
    ends_at: datetime
    venue: str | None
    capacity: int
    fee_paise_override: int | None
    status: str
    seats_taken: int


def _batch_out(b: ClassBatch, taken: int) -> BatchOut:
    return BatchOut(
        id=b.id,
        class_id=b.class_id,
        starts_at=b.starts_at,
        ends_at=b.ends_at,
        venue=b.venue,
        capacity=b.capacity,
        fee_paise_override=b.fee_paise_override,
        status=b.status,
        seats_taken=taken,
    )


@router.get("/classes/{class_id}/batches", response_model=list[BatchOut])
async def list_batches(
    class_id: uuid.UUID, _: User = Depends(owner_only), session: AsyncSession = Depends(get_session)
):
    rows = list(
        await session.scalars(
            select(ClassBatch)
            .where(ClassBatch.class_id == class_id)
            .order_by(ClassBatch.starts_at.desc())
        )
    )
    taken = await count_batch_seats(session, [b.id for b in rows])
    return [_batch_out(b, taken.get(b.id, 0)) for b in rows]


@router.post("/classes/{class_id}/batches", response_model=BatchOut, status_code=201)
async def create_batch(
    class_id: uuid.UUID,
    body: BatchIn,
    user: User = Depends(owner_only),
    session: AsyncSession = Depends(get_session),
):
    if not await session.get(Class, class_id):
        raise HTTPException(404, "Class not found")
    if body.ends_at <= body.starts_at:
        raise HTTPException(422, "The batch must end after it starts")
    if body.starts_at <= datetime.now(UTC):
        raise HTTPException(422, "The batch must start in the future")
    b = ClassBatch(class_id=class_id, status="scheduled", **body.model_dump())
    session.add(b)
    await session.flush()
    audit(
        session,
        user,
        "batch.create",
        "class_batch",
        b.id,
        {"starts_at": str(b.starts_at), "capacity": b.capacity},
    )
    await session.commit()
    await revalidate("classes")
    return _batch_out(b, 0)


async def _locked_batch(session: AsyncSession, batch_id: uuid.UUID) -> ClassBatch:
    b = await session.scalar(select(ClassBatch).where(ClassBatch.id == batch_id).with_for_update())
    if b is None:
        raise HTTPException(404, "Batch not found")
    return b


@router.patch("/batches/{batch_id}", response_model=BatchOut)
async def update_batch(
    batch_id: uuid.UUID,
    body: BatchIn,
    user: User = Depends(owner_only),
    session: AsyncSession = Depends(get_session),
):
    b = await _locked_batch(session, batch_id)  # same lock new enrolments take: capacity can't race
    if body.ends_at <= body.starts_at:
        raise HTTPException(422, "The batch must end after it starts")
    taken = (await count_batch_seats(session, [b.id])).get(b.id, 0)
    if body.capacity < taken:
        raise HTTPException(409, f"{taken} seats are already taken; capacity can't go below that")
    audit(session, user, "batch.update", "class_batch", b.id, changes(body.model_dump(), b))
    for k, v in body.model_dump().items():
        setattr(b, k, v)
    await session.commit()
    await revalidate("classes")
    return _batch_out(b, taken)


@router.post("/batches/{batch_id}/cancel", response_model=BatchOut)
async def cancel_batch(
    batch_id: uuid.UUID,
    user: User = Depends(owner_only),
    session: AsyncSession = Depends(get_session),
):
    b = await _locked_batch(session, batch_id)
    taken = (await count_batch_seats(session, [b.id])).get(b.id, 0)
    if taken:
        raise HTTPException(
            409, f"{taken} students are enrolled. Cancel or refund their bookings first."
        )
    b.status = "cancelled"
    audit(session, user, "batch.cancel", "class_batch", b.id, None)
    await session.commit()
    await revalidate("classes")
    return _batch_out(b, 0)


class StudentOut(BaseModel):
    booking_id: uuid.UUID
    ref_code: str
    status: str
    name: str
    phone: str
    paid_paise: int
    total_paise: int


@router.get("/batches/{batch_id}/students", response_model=list[StudentOut])
async def batch_students(
    batch_id: uuid.UUID, _: User = Depends(owner_only), session: AsyncSession = Depends(get_session)
):
    rows = await session.execute(
        select(Booking, Customer)
        .join(Customer, Customer.id == Booking.customer_id)
        .where(Booking.class_batch_id == batch_id, occupying())
        .order_by(Booking.created_at)
    )
    return [
        StudentOut(
            booking_id=b.id,
            ref_code=b.ref_code,
            status=b.status,
            name=c.name,
            phone=c.phone,
            paid_paise=b.paid_paise,
            total_paise=b.total_paise,
        )
        for b, c in rows
    ]
