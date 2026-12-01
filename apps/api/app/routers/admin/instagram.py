import re
import uuid
from datetime import UTC, datetime, timedelta

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field, field_validator
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import InstagramAccount, InstagramPost, Media, User
from app.db.session import get_session
from app.routers.deps import current_user, owner_only
from app.services import instagram as ig
from app.services.revalidate import revalidate
from app.workers.enqueue import enqueue_instagram_sync

router = APIRouter(prefix="/admin/instagram", tags=["admin-instagram"])

_PERMALINK_RE = re.compile(r"^https://(www\.)?instagram\.com/(p|reel|tv)/[A-Za-z0-9_-]+/?$")


class AccountOut(BaseModel):
    connected: bool
    username: str | None
    token_expires_at: datetime | None
    last_sync_at: datetime | None
    last_sync_status: str | None
    last_error: str | None
    needs_attention: bool


class PostOut(BaseModel):
    id: uuid.UUID
    source: str
    permalink: str
    caption: str | None
    media_type: str
    posted_at: datetime | None
    media_url: str | None
    is_hidden: bool
    is_pinned: bool
    pin_order: int | None


class AdminView(BaseModel):
    account: AccountOut
    posts: list[PostOut]


class ManualPostIn(BaseModel):
    permalink: str = Field(max_length=500)
    media_id: uuid.UUID
    caption: str | None = Field(default=None, max_length=2200)
    posted_at: datetime | None = None
    pin_order: int | None = Field(default=None, ge=0, le=1000)

    @field_validator("permalink")
    @classmethod
    def valid_permalink(cls, v: str) -> str:
        v = v.strip()
        if not _PERMALINK_RE.match(v):
            raise ValueError("Use a post link like https://www.instagram.com/p/XXXX/")
        return v


class PostPatch(BaseModel):
    is_hidden: bool | None = None
    is_pinned: bool | None = None
    pin_order: int | None = Field(default=None, ge=0, le=1000)


class TokenIn(BaseModel):
    access_token: str = Field(min_length=20, max_length=1000)


def _account_out(acct: InstagramAccount | None) -> AccountOut:
    if acct is None or not acct.access_token_enc:
        return AccountOut(
            connected=False,
            username=None,
            token_expires_at=None,
            last_sync_at=None,
            last_sync_status=None,
            last_error=None,
            needs_attention=False,
        )
    expires = acct.token_expires_at
    soon = expires is not None and expires - datetime.now(UTC) < timedelta(days=7)
    return AccountOut(
        connected=True,
        username=acct.username,
        token_expires_at=acct.token_expires_at,
        last_sync_at=acct.last_sync_at,
        last_sync_status=acct.last_sync_status,
        last_error=acct.last_error,
        needs_attention=bool(soon or acct.last_sync_status == "error"),
    )


def _post_out(p: InstagramPost, m: Media | None) -> PostOut:
    return PostOut(
        id=p.id,
        source=p.source,
        permalink=p.permalink,
        caption=p.caption,
        media_type=p.media_type,
        posted_at=p.posted_at,
        media_url=m.url if m else None,
        is_hidden=p.is_hidden,
        is_pinned=p.is_pinned,
        pin_order=p.pin_order,
    )


@router.get("", response_model=AdminView)
async def admin_view(
    _: User = Depends(current_user), session: AsyncSession = Depends(get_session)
) -> AdminView:
    rows = (
        await session.execute(
            select(InstagramPost, Media)
            .outerjoin(Media, Media.id == InstagramPost.media_id)
            .order_by(InstagramPost.posted_at.desc().nulls_last(), InstagramPost.created_at.desc())
        )
    ).all()
    acct = await session.get(InstagramAccount, "primary")
    return AdminView(account=_account_out(acct), posts=[_post_out(p, m) for p, m in rows])


@router.post("/posts", response_model=PostOut, status_code=201)
async def add_manual_post(
    body: ManualPostIn,
    _: User = Depends(current_user),
    session: AsyncSession = Depends(get_session),
) -> PostOut:
    """Hand-pick a post: paste its Instagram link and choose an image from the media library."""
    media = await session.get(Media, body.media_id)
    if media is None or media.kind != "image":
        raise HTTPException(422, "Choose an image from the media library")
    post = InstagramPost(
        source="manual",
        permalink=body.permalink,
        caption=body.caption,
        posted_at=body.posted_at,
        media_id=media.id,
        is_pinned=True,
        pin_order=body.pin_order,
    )
    session.add(post)
    await session.commit()
    await revalidate("instagram")
    return _post_out(post, media)


@router.patch("/posts/{post_id}", response_model=PostOut)
async def patch_post(
    post_id: uuid.UUID,
    body: PostPatch,
    _: User = Depends(current_user),
    session: AsyncSession = Depends(get_session),
) -> PostOut:
    post = await session.get(InstagramPost, post_id)
    if post is None:
        raise HTTPException(404, "Post not found")
    for field, value in body.model_dump(exclude_unset=True).items():
        setattr(post, field, value)
    await session.commit()
    await revalidate("instagram")
    return _post_out(post, await session.get(Media, post.media_id) if post.media_id else None)


@router.delete("/posts/{post_id}", status_code=204)
async def delete_post(
    post_id: uuid.UUID,
    _: User = Depends(current_user),
    session: AsyncSession = Depends(get_session),
) -> None:
    post = await session.get(InstagramPost, post_id)
    if post is None:
        raise HTTPException(404, "Post not found")
    if post.source != "manual":
        raise HTTPException(
            409, "Synced posts can't be deleted (they would come back). Hide it instead."
        )
    await session.delete(post)
    await session.commit()
    await revalidate("instagram")


@router.put("/token", response_model=AccountOut)
async def replace_token(
    body: TokenIn,
    _: User = Depends(owner_only),
    session: AsyncSession = Depends(get_session),
) -> AccountOut:
    """Owner pastes a fresh long-lived token (e.g. after it expired). Validated before saving."""
    try:
        acct = await ig.set_token(session, body.access_token.strip())
    except ig.InstagramAuthError as e:
        await session.rollback()
        raise HTTPException(422, f"Instagram rejected this token: {e}") from e
    except ig.InstagramError as e:
        await session.rollback()
        raise HTTPException(502, f"Could not reach Instagram: {e}") from e
    await session.commit()
    return _account_out(acct)


@router.post("/sync", status_code=202)
async def sync_now(_: User = Depends(current_user)) -> dict[str, str]:
    if not enqueue_instagram_sync():
        raise HTTPException(503, "Background worker is unavailable. Try again shortly.")
    return {"status": "queued"}
