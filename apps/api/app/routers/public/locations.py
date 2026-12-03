"""Public location pages (spec section 10). Only published pages are ever returned."""

from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import Location
from app.db.session import get_session
from app.routers.public.cache import public_cache

router = APIRouter(tags=["public"], dependencies=[Depends(public_cache)])


class LocationSummary(BaseModel):
    slug: str
    town: str
    updated_at: datetime | None


class LocationPage(LocationSummary):
    headline: str | None
    intro: str
    body: str
    travel_note: str | None
    faqs: list[dict[str, str]]
    seo_title: str | None
    seo_description: str | None


@router.get("/locations", response_model=list[LocationSummary])
async def locations(session: AsyncSession = Depends(get_session)) -> list[LocationSummary]:
    rows = await session.scalars(
        select(Location)
        .where(Location.is_published.is_(True))
        .order_by(Location.sort_order, Location.town)
    )
    return [LocationSummary(slug=r.slug, town=r.town, updated_at=r.updated_at) for r in rows]


@router.get("/locations/{slug}", response_model=LocationPage)
async def location(slug: str, session: AsyncSession = Depends(get_session)) -> LocationPage:
    row = await session.scalar(
        select(Location).where(Location.slug == slug, Location.is_published.is_(True))
    )
    if row is None:
        raise HTTPException(404, "Location not found")
    return LocationPage(
        slug=row.slug,
        town=row.town,
        updated_at=row.updated_at,
        headline=row.headline,
        intro=row.intro,
        body=row.body,
        travel_note=row.travel_note,
        faqs=row.faqs or [],
        seo_title=row.seo_title,
        seo_description=row.seo_description,
    )
