"""Public blog. Only published posts are returned; a translation is linked only when it is live."""

from datetime import datetime
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import BlogPost, Media
from app.db.session import get_session
from app.routers.public.cache import public_cache
from app.routers.public.content import MediaRef, media_ref
from app.services.blog import reading_minutes

router = APIRouter(tags=["public"], dependencies=[Depends(public_cache)])


class PostSummary(BaseModel):
    slug: str
    lang: Literal["en", "ta"]
    title: str
    excerpt: str
    author: str | None
    published_at: datetime | None
    updated_at: datetime | None
    reading_minutes: int
    cover: MediaRef | None


class PostPage(PostSummary):
    body: str
    seo_title: str | None
    seo_description: str | None
    translation: dict[str, str] | None  # {"slug": ..., "lang": ...} of the live translation


async def _cover(session: AsyncSession, post: BlogPost) -> MediaRef | None:
    if not post.cover_media_id:
        return None
    m = await session.get(Media, post.cover_media_id)
    return media_ref(m) if m else None


async def _summary(session: AsyncSession, p: BlogPost) -> PostSummary:
    return PostSummary(
        slug=p.slug,
        lang=p.lang,  # type: ignore[arg-type]
        title=p.title,
        excerpt=p.excerpt,
        author=p.author,
        published_at=p.published_at,
        updated_at=p.updated_at,
        reading_minutes=reading_minutes(p.body),
        cover=await _cover(session, p),
    )


@router.get("/blog", response_model=list[PostSummary])
async def posts(
    lang: Literal["en", "ta"] | None = Query(default=None),
    session: AsyncSession = Depends(get_session),
) -> list[PostSummary]:
    q = select(BlogPost).where(BlogPost.is_published.is_(True))
    if lang:
        q = q.where(BlogPost.lang == lang)
    rows = await session.scalars(q.order_by(BlogPost.published_at.desc()))
    return [await _summary(session, p) for p in rows]


@router.get("/blog/{slug}", response_model=PostPage)
async def post(slug: str, session: AsyncSession = Depends(get_session)) -> PostPage:
    p = await session.scalar(
        select(BlogPost).where(BlogPost.slug == slug, BlogPost.is_published.is_(True))
    )
    if p is None:
        raise HTTPException(404, "Post not found")
    translation = None
    if p.translation_slug:
        t = await session.scalar(
            select(BlogPost).where(
                BlogPost.slug == p.translation_slug, BlogPost.is_published.is_(True)
            )
        )
        if t is not None:
            translation = {"slug": t.slug, "lang": t.lang}
    base = await _summary(session, p)
    return PostPage(
        **base.model_dump(),
        body=p.body,
        seo_title=p.seo_title,
        seo_description=p.seo_description,
        translation=translation,
    )
