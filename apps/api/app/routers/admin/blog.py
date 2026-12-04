"""Blog (owner only). A post is published only when finished and in its own language."""

import uuid
from datetime import UTC, datetime
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field, StringConstraints
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import BlogPost, Media, User
from app.db.session import get_session
from app.routers.admin.common import SLUG_RE, audit
from app.routers.deps import owner_only
from app.services import blog as svc
from app.services.revalidate import revalidate

router = APIRouter(prefix="/admin", tags=["admin-blog"])

PostSlug = Annotated[str, StringConstraints(pattern=SLUG_RE, min_length=3, max_length=120)]


class BlogIn(BaseModel):
    slug: PostSlug
    lang: Literal["en", "ta"] = "en"
    title: str = Field(min_length=2, max_length=200)
    excerpt: str = Field(default="", max_length=600)
    body: str = Field(default="", max_length=40000)
    cover_media_id: uuid.UUID | None = None
    author: str | None = Field(default=None, max_length=120)
    translation_slug: PostSlug | None = None
    seo_title: str | None = Field(default=None, max_length=60)
    seo_description: str | None = Field(default=None, max_length=155)
    is_published: bool = False


class BlogOut(BlogIn):
    id: uuid.UUID
    problems: list[str]
    published_at: datetime | None
    updated_at: datetime | None


def _out(p: BlogPost) -> BlogOut:
    return BlogOut(
        id=p.id,
        slug=p.slug,
        lang=p.lang,  # type: ignore[arg-type]
        title=p.title,
        excerpt=p.excerpt,
        body=p.body,
        cover_media_id=p.cover_media_id,
        author=p.author,
        translation_slug=p.translation_slug,
        seo_title=p.seo_title,
        seo_description=p.seo_description,
        is_published=p.is_published,
        problems=svc.content_problems(lang=p.lang, title=p.title, excerpt=p.excerpt, body=p.body),
        published_at=p.published_at,
        updated_at=p.updated_at,
    )


async def _check(session: AsyncSession, body: BlogIn) -> None:
    if body.cover_media_id and await session.get(Media, body.cover_media_id) is None:
        raise HTTPException(422, "Cover image not found")
    if body.translation_slug:
        other = await session.scalar(select(BlogPost).where(BlogPost.slug == body.translation_slug))
        if other is None or other.slug == body.slug:
            raise HTTPException(422, "The translation must be another existing post")
        if other.lang == body.lang:
            raise HTTPException(422, "A translation must be in the other language")
    if body.is_published:
        problems = svc.content_problems(
            lang=body.lang, title=body.title, excerpt=body.excerpt, body=body.body
        )
        if problems:
            raise HTTPException(
                422,
                {"code": "not_publishable", "message": "Can't publish yet: " + "; ".join(problems)},
            )


def _apply(post: BlogPost, body: BlogIn) -> None:
    was_live = post.is_published
    for k, v in body.model_dump().items():
        setattr(post, k, v)
    if body.is_published and not was_live and post.published_at is None:
        post.published_at = datetime.now(UTC)


async def _commit(session: AsyncSession) -> None:
    try:
        await session.commit()
    except IntegrityError as e:
        await session.rollback()
        raise HTTPException(409, "That web address is already in use") from e


@router.get("/blog", response_model=list[BlogOut])
async def list_posts(
    _: User = Depends(owner_only), session: AsyncSession = Depends(get_session)
) -> list[BlogOut]:
    rows = await session.scalars(
        select(BlogPost).order_by(
            BlogPost.published_at.desc().nullsfirst(), BlogPost.created_at.desc()
        )
    )
    return [_out(r) for r in rows]


@router.post("/blog", response_model=BlogOut, status_code=201)
async def create_post(
    body: BlogIn, user: User = Depends(owner_only), session: AsyncSession = Depends(get_session)
) -> BlogOut:
    await _check(session, body)
    post = BlogPost()
    _apply(post, body)
    session.add(post)
    try:
        await session.flush()
    except IntegrityError as e:
        await session.rollback()
        raise HTTPException(409, "That web address is already in use") from e
    audit(session, user, "blog.create", "blog_post", post.id, {"slug": post.slug})
    await _commit(session)
    await session.refresh(post)
    await revalidate("blog")
    return _out(post)


@router.put("/blog/{post_id}", response_model=BlogOut)
async def update_post(
    post_id: uuid.UUID,
    body: BlogIn,
    user: User = Depends(owner_only),
    session: AsyncSession = Depends(get_session),
) -> BlogOut:
    post = await session.get(BlogPost, post_id)
    if post is None:
        raise HTTPException(404, "Post not found")
    await _check(session, body)
    _apply(post, body)
    audit(
        session,
        user,
        "blog.update",
        "blog_post",
        post.id,
        {"slug": post.slug, "live": post.is_published},
    )
    await _commit(session)
    await session.refresh(post)
    await revalidate("blog")
    return _out(post)


@router.delete("/blog/{post_id}", status_code=204)
async def delete_post(
    post_id: uuid.UUID,
    user: User = Depends(owner_only),
    session: AsyncSession = Depends(get_session),
) -> None:
    post = await session.get(BlogPost, post_id)
    if post is None:
        raise HTTPException(404, "Post not found")
    audit(session, user, "blog.delete", "blog_post", post.id, {"slug": post.slug})
    await session.delete(post)
    await session.commit()
    await revalidate("blog")
