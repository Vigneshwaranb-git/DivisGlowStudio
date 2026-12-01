import uuid
from typing import Any

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import Faq, GalleryItem, Media, Service, SiteSetting, Testimonial
from app.db.session import get_session
from app.routers.public.cache import public_cache

router = APIRouter(tags=["public"], dependencies=[Depends(public_cache)])

GALLERY_CATEGORIES = (
    "bridal",
    "reception",
    "engagement",
    "party",
    "saree-draping",
    "students",
    "behind-the-scenes",
)
# Only these site_settings keys are ever exposed publicly. Everything else stays admin-only.
PUBLIC_SETTING_KEYS = ("business", "hours", "stats", "announcement", "hero")


class MediaRef(BaseModel):
    id: uuid.UUID
    kind: str
    url: str
    width: int | None
    height: int | None
    alt_text: str | None
    blur_data_url: str | None
    is_placeholder: bool
    variants: dict[str, dict[str, Any]] | None


def media_ref(m: Media) -> MediaRef:
    # Storage keys are internal: expose only url/width/height for each variant.
    variants = {
        w: {"url": v["url"], "width": v["width"], "height": v["height"]}
        for w, v in (m.variants or {}).items()
    } or None
    return MediaRef(
        id=m.id,
        kind=m.kind,
        url=m.url,
        width=m.width,
        height=m.height,
        alt_text=m.alt_text,
        blur_data_url=m.blur_data_url,
        is_placeholder=m.is_placeholder,
        variants=variants,
    )


class GalleryItemOut(BaseModel):
    id: uuid.UUID
    category: str
    caption: str | None
    look_name: str | None
    is_featured: bool
    media: MediaRef
    before: MediaRef | None


class GalleryPage(BaseModel):
    items: list[GalleryItemOut]
    total: int
    page: int
    page_size: int


class TestimonialOut(BaseModel):
    id: uuid.UUID
    customer_name: str
    rating: int
    body: str
    service_slug: str | None
    source: str | None
    media: MediaRef | None


class FaqOut(BaseModel):
    id: uuid.UUID
    group: str
    question: str
    answer_md: str


@router.get("/gallery", response_model=GalleryPage)
async def gallery(
    category: str | None = Query(default=None, max_length=40),
    before_only: bool = False,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=24, ge=1, le=100),
    session: AsyncSession = Depends(get_session),
) -> GalleryPage:
    where = [GalleryItem.is_published.is_(True), Media.status == "published"]
    if category:
        where.append(GalleryItem.category == category)
    if before_only:  # items that have a before/after pair
        where.append(GalleryItem.before_media_id.is_not(None))
    base = select(GalleryItem).join(Media, Media.id == GalleryItem.media_id).where(*where)
    total = int(
        await session.scalar(
            select(func.count())
            .select_from(GalleryItem)
            .join(Media, Media.id == GalleryItem.media_id)
            .where(*where)
        )
        or 0
    )
    items = list(
        await session.scalars(
            base.order_by(
                GalleryItem.is_featured.desc(),
                GalleryItem.sort_order,
                GalleryItem.created_at.desc(),
            )
            .limit(page_size)
            .offset((page - 1) * page_size)
        )
    )
    ids = {i.media_id for i in items} | {i.before_media_id for i in items if i.before_media_id}
    media = {m.id: m for m in await session.scalars(select(Media).where(Media.id.in_(ids)))}
    return GalleryPage(
        total=total,
        page=page,
        page_size=page_size,
        items=[
            GalleryItemOut(
                id=i.id,
                category=i.category,
                caption=i.caption,
                look_name=i.look_name,
                is_featured=i.is_featured,
                media=media_ref(media[i.media_id]),
                before=media_ref(media[i.before_media_id])
                if i.before_media_id and i.before_media_id in media
                else None,
            )
            for i in items
        ],
    )


@router.get("/testimonials", response_model=list[TestimonialOut])
async def testimonials(
    service: str | None = Query(default=None, max_length=200),
    session: AsyncSession = Depends(get_session),
) -> list[TestimonialOut]:
    q = (
        select(Testimonial, Service.slug)
        .outerjoin(Service, Service.id == Testimonial.service_id)
        .where(Testimonial.is_published.is_(True))
        .order_by(Testimonial.sort_order, Testimonial.created_at.desc())
    )
    if service:
        q = q.where(Service.slug == service)
    rows = (await session.execute(q)).all()
    ids = {t.media_id for t, _ in rows if t.media_id}
    media = {m.id: m for m in await session.scalars(select(Media).where(Media.id.in_(ids)))}
    return [
        TestimonialOut(
            id=t.id,
            customer_name=t.customer_name,
            rating=t.rating,
            body=t.body,
            service_slug=slug,
            source=t.source,
            media=media_ref(media[t.media_id]) if t.media_id and t.media_id in media else None,
        )
        for t, slug in rows
    ]


@router.get("/faqs", response_model=list[FaqOut])
async def faqs(session: AsyncSession = Depends(get_session)) -> list[FaqOut]:
    rows = await session.scalars(
        select(Faq).where(Faq.is_published.is_(True)).order_by(Faq.group_name, Faq.sort_order)
    )
    return [
        FaqOut(id=f.id, group=f.group_name, question=f.question, answer_md=f.answer_md)
        for f in rows
    ]


@router.get("/settings/public")
async def public_settings(session: AsyncSession = Depends(get_session)) -> dict[str, Any]:
    rows = await session.scalars(
        select(SiteSetting).where(SiteSetting.key.in_(PUBLIC_SETTING_KEYS))
    )
    return {s.key: s.value for s in rows}
