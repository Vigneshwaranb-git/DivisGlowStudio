import uuid
from datetime import UTC, date, datetime

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, ConfigDict
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import Class, ClassBatch, Service, ServiceAddon, ServiceCategory
from app.db.session import get_session
from app.services.availability import count_batch_seats, day_slots, month_availability

router = APIRouter(tags=["public"])


class AddonOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    name: str
    price_paise: int


class ServiceOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    name: str
    slug: str
    category: str
    short_desc: str | None
    description_md: str | None
    base_price_paise: int | None
    price_label: str | None
    duration_minutes: int | None
    booking_mode: str
    booking_unit: str
    advance_percent: int
    inclusions: list | None
    addons: list[AddonOut]


class BatchOut(BaseModel):
    id: uuid.UUID
    starts_at: datetime
    ends_at: datetime
    venue: str | None
    fee_paise: int
    seats_left: int


class ClassOut(BaseModel):
    id: uuid.UUID
    name: str
    slug: str
    summary: str | None
    description_md: str | None
    syllabus: list | None
    duration_text: str | None
    what_to_bring: list | None
    gives_certificate: bool
    fee_paise: int
    batches: list[BatchOut]


async def _services(session: AsyncSession, slug: str | None = None) -> list[ServiceOut]:
    q = (
        select(Service, ServiceCategory.slug)
        .join(ServiceCategory, ServiceCategory.id == Service.category_id)
        .where(Service.is_active.is_(True))
        .order_by(Service.sort_order, Service.name)
    )
    if slug:
        q = q.where(Service.slug == slug)
    rows = (await session.execute(q)).all()
    out = []
    for svc, cat in rows:
        addons = list(
            await session.scalars(
                select(ServiceAddon).where(
                    ServiceAddon.service_id == svc.id, ServiceAddon.is_active.is_(True)
                )
            )
        )
        out.append(
            ServiceOut(
                id=svc.id,
                name=svc.name,
                slug=svc.slug,
                category=cat,
                short_desc=svc.short_desc,
                description_md=svc.description_md,
                base_price_paise=svc.base_price_paise,
                price_label=svc.price_label,
                duration_minutes=svc.duration_minutes,
                booking_mode=svc.booking_mode,
                booking_unit=svc.booking_unit,
                advance_percent=svc.advance_percent,
                inclusions=svc.inclusions,
                addons=[AddonOut.model_validate(a) for a in addons],
            )
        )
    return out


async def _classes(session: AsyncSession, slug: str | None = None) -> list[ClassOut]:
    q = select(Class).where(Class.is_active.is_(True)).order_by(Class.name)
    if slug:
        q = q.where(Class.slug == slug)
    out = []
    for c in await session.scalars(q):
        batches = list(
            await session.scalars(
                select(ClassBatch)
                .where(
                    ClassBatch.class_id == c.id,
                    ClassBatch.status.in_(("scheduled", "full")),
                    ClassBatch.starts_at > datetime.now(UTC),
                )
                .order_by(ClassBatch.starts_at)
            )
        )
        taken = await count_batch_seats(session, [b.id for b in batches])
        out.append(
            ClassOut(
                id=c.id,
                name=c.name,
                slug=c.slug,
                summary=c.summary,
                description_md=c.description_md,
                syllabus=c.syllabus,
                duration_text=c.duration_text,
                what_to_bring=c.what_to_bring,
                gives_certificate=c.gives_certificate,
                fee_paise=c.fee_paise,
                batches=[
                    BatchOut(
                        id=b.id,
                        starts_at=b.starts_at,
                        ends_at=b.ends_at,
                        venue=b.venue,
                        fee_paise=b.fee_paise_override
                        if b.fee_paise_override is not None
                        else c.fee_paise,
                        seats_left=max(0, b.capacity - taken.get(b.id, 0)),
                    )
                    for b in batches
                ],
            )
        )
    return out


@router.get("/services", response_model=list[ServiceOut])
async def list_services(session: AsyncSession = Depends(get_session)) -> list[ServiceOut]:
    return await _services(session)


@router.get("/services/{slug}", response_model=ServiceOut)
async def get_service(slug: str, session: AsyncSession = Depends(get_session)) -> ServiceOut:
    found = await _services(session, slug)
    if not found:
        raise HTTPException(404, "Service not found")
    return found[0]


@router.get("/classes", response_model=list[ClassOut])
async def list_classes(session: AsyncSession = Depends(get_session)) -> list[ClassOut]:
    return await _classes(session)


@router.get("/classes/{slug}", response_model=ClassOut)
async def get_class(slug: str, session: AsyncSession = Depends(get_session)) -> ClassOut:
    found = await _classes(session, slug)
    if not found:
        raise HTTPException(404, "Class not found")
    return found[0]


@router.get("/availability")
async def availability(
    service_id: uuid.UUID,
    month: str | None = Query(default=None, pattern=r"^\d{4}-(0[1-9]|1[0-2])$"),
    day: date | None = None,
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
