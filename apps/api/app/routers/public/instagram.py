import uuid
from datetime import datetime

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import InstagramAccount, InstagramPost, Media
from app.db.session import get_session
from app.routers.public.cache import public_cache
from app.routers.public.content import MediaRef, media_ref

router = APIRouter(tags=["public"], dependencies=[Depends(public_cache)])


class InstagramPostOut(BaseModel):
    id: uuid.UUID
    permalink: str
    caption: str | None
    media_type: str
    posted_at: datetime | None
    media: MediaRef


class InstagramFeed(BaseModel):
    username: str | None
    items: list[InstagramPostOut]


def feed_query(limit: int):
    """Pinned posts first, then newest. Hidden posts and posts without media never show."""
    return (
        select(InstagramPost, Media)
        .join(Media, Media.id == InstagramPost.media_id)
        .where(InstagramPost.is_hidden.is_(False), Media.status == "published")
        .order_by(
            InstagramPost.is_pinned.desc(),
            InstagramPost.pin_order.asc().nulls_last(),
            InstagramPost.posted_at.desc().nulls_last(),
            InstagramPost.created_at.desc(),
        )
        .limit(limit)
    )


@router.get("/instagram", response_model=InstagramFeed)
async def instagram_feed(
    limit: int = Query(default=6, ge=1, le=12),
    session: AsyncSession = Depends(get_session),
) -> InstagramFeed:
    rows = (await session.execute(feed_query(limit))).all()
    acct = await session.get(InstagramAccount, "primary")
    return InstagramFeed(
        username=acct.username if acct else None,
        items=[
            InstagramPostOut(
                id=p.id,
                permalink=p.permalink,
                caption=p.caption,
                media_type=p.media_type,
                posted_at=p.posted_at,
                media=media_ref(m),
            )
            for p, m in rows
        ],
    )
