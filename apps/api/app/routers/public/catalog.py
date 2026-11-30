import uuid
from collections import defaultdict
from datetime import UTC, datetime

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import Class, ClassBatch, Service, ServiceAddon, ServiceCategory
from app.db.session import get_session
from app.routers.public.cache import public_cache
from app.services.occupancy import count_batch_seats

router = APIRouter(tags=["public"], dependencies=[Depends(public_cache)])


class AddonOut(BaseModel):
    id: uuid.UUID
    name: str
    price_paise: int


class ServiceOut(BaseModel):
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
    is_featured: bool
    seo_title: str | None
    seo_description: str | None
    cover_url: str | None
    updated_at: datetime | None
    addons: list[AddonOut]


class BatchOut(BaseModel):
    id: uuid.UUID
    starts_at: datetime
    ends_at: datetime
    venue: str | None
    capacity: int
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
    seo_title: str | None
    seo_description: str | None
    cover_url: str | None
    updated_at: datetime | None
    batches: list[BatchOut]


async def _cover_urls(session: AsyncSession, media_ids: set[uuid.UUID]) -> dict[uuid.UUID, str]:
    from app.db.models import Media

    if not media_ids:
        return {}
    rows = await session.execute(select(Media.id, Media.url).where(Media.id.in_(media_ids)))
    return {mid: url for mid, url in rows}


async def load_services(session: AsyncSession, slug: str | None = None) -> list[ServiceOut]:
    q = (
        select(Service, ServiceCategory.slug)
        .join(ServiceCategory, ServiceCategory.id == Service.category_id)
        .where(Service.is_active.is_(True))
        .order_by(ServiceCategory.sort_order, Service.sort_order, Service.name)
    )
    if slug:
        q = q.where(Service.slug == slug)
    rows = (await session.execute(q)).all()
    if not rows:
        return []
    addons: dict[uuid.UUID, list[AddonOut]] = defaultdict(list)
    addon_rows = await session.scalars(
        select(ServiceAddon).where(
            ServiceAddon.service_id.in_([s.id for s, _ in rows]), ServiceAddon.is_active.is_(True)
        )
    )
    for a in addon_rows:
        addons[a.service_id].append(AddonOut(id=a.id, name=a.name, price_paise=a.price_paise))
    covers = await _cover_urls(session, {s.cover_media_id for s, _ in rows if s.cover_media_id})
    return [
        ServiceOut(
            id=s.id,
            name=s.name,
            slug=s.slug,
            category=cat,
            short_desc=s.short_desc,
            description_md=s.description_md,
            base_price_paise=s.base_price_paise,
            price_label=s.price_label,
            duration_minutes=s.duration_minutes,
            booking_mode=s.booking_mode,
            booking_unit=s.booking_unit,
            advance_percent=s.advance_percent,
            inclusions=s.inclusions,
            is_featured=s.is_featured,
            seo_title=s.seo_title,
            seo_description=s.seo_description,
            cover_url=covers.get(s.cover_media_id) if s.cover_media_id else None,
            updated_at=s.updated_at or s.created_at,
            addons=addons.get(s.id, []),
        )
        for s, cat in rows
    ]


async def load_classes(session: AsyncSession, slug: str | None = None) -> list[ClassOut]:
    q = select(Class).where(Class.is_active.is_(True)).order_by(Class.name)
    if slug:
        q = q.where(Class.slug == slug)
    classes = list(await session.scalars(q))
    if not classes:
        return []
    batches = list(
        await session.scalars(
            select(ClassBatch)
            .where(
                ClassBatch.class_id.in_([c.id for c in classes]),
                ClassBatch.status.in_(("scheduled", "full")),
                ClassBatch.starts_at > datetime.now(UTC),
            )
            .order_by(ClassBatch.starts_at)
        )
    )
    taken = await count_batch_seats(session, [b.id for b in batches])
    by_class: dict[uuid.UUID, list[ClassBatch]] = defaultdict(list)
    for b in batches:
        by_class[b.class_id].append(b)
    covers = await _cover_urls(session, {c.cover_media_id for c in classes if c.cover_media_id})
    out = []
    for c in classes:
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
                seo_title=c.seo_title,
                seo_description=c.seo_description,
                cover_url=covers.get(c.cover_media_id) if c.cover_media_id else None,
                updated_at=c.updated_at or c.created_at,
                batches=[
                    BatchOut(
                        id=b.id,
                        starts_at=b.starts_at,
                        ends_at=b.ends_at,
                        venue=b.venue,
                        capacity=b.capacity,
                        fee_paise=b.fee_paise_override
                        if b.fee_paise_override is not None
                        else c.fee_paise,
                        seats_left=0
                        if b.status == "full"
                        else max(0, b.capacity - taken.get(b.id, 0)),
                    )
                    for b in by_class.get(c.id, [])
                ],
            )
        )
    return out


@router.get("/services", response_model=list[ServiceOut])
async def list_services(session: AsyncSession = Depends(get_session)) -> list[ServiceOut]:
    return await load_services(session)


@router.get("/services/{slug}", response_model=ServiceOut)
async def get_service(slug: str, session: AsyncSession = Depends(get_session)) -> ServiceOut:
    found = await load_services(session, slug)
    if not found:
        raise HTTPException(404, "Service not found")
    return found[0]


@router.get("/classes", response_model=list[ClassOut])
async def list_classes(session: AsyncSession = Depends(get_session)) -> list[ClassOut]:
    return await load_classes(session)


@router.get("/classes/{slug}", response_model=ClassOut)
async def get_class(slug: str, session: AsyncSession = Depends(get_session)) -> ClassOut:
    found = await load_classes(session, slug)
    if not found:
        raise HTTPException(404, "Class not found")
    return found[0]
