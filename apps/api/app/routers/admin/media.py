import asyncio
import re
import uuid
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import Media, User
from app.db.session import get_session
from app.routers.deps import current_user
from app.services.images import ImageRejectedError, process_image
from app.services.storage import Storage, StorageNotConfiguredError, get_storage

router = APIRouter(prefix="/admin/media", tags=["admin-media"])

MB = 1024 * 1024
IMAGE_TYPES = {"image/jpeg": "jpg", "image/png": "png", "image/webp": "webp"}
VIDEO_TYPES = {"video/mp4": "mp4"}
MAX_IMAGE_BYTES = 10 * MB  # spec section 12
MAX_VIDEO_BYTES = 200 * MB


def _storage(storage: Storage = Depends(get_storage)) -> Storage:
    return storage


class PresignIn(BaseModel):
    content_type: str
    size: int = Field(gt=0)


class PresignOut(BaseModel):
    key: str
    upload_url: str
    fields: dict[str, str]
    max_bytes: int


class CompleteIn(BaseModel):
    key: str
    alt_text: str | None = Field(default=None, max_length=300)
    watermark: bool = True


class MediaOut(BaseModel):
    id: uuid.UUID
    kind: str
    url: str
    width: int | None
    height: int | None
    alt_text: str | None
    variants: dict | None
    status: str


def _out(m: Media) -> MediaOut:
    return MediaOut(
        id=m.id,
        kind=m.kind,
        url=m.url,
        width=m.width,
        height=m.height,
        alt_text=m.alt_text,
        variants=m.variants,
        status=m.status,
    )


_KEY_RE = re.compile(r"^uploads/[0-9a-f-]{36}\.(jpg|png|webp|mp4)$")


@router.post("/presign", response_model=PresignOut)
async def presign(
    body: PresignIn,
    _: User = Depends(current_user),
    storage: Storage = Depends(_storage),
) -> PresignOut:
    if body.content_type in IMAGE_TYPES:
        limit, ext = MAX_IMAGE_BYTES, IMAGE_TYPES[body.content_type]
    elif body.content_type in VIDEO_TYPES:
        limit, ext = MAX_VIDEO_BYTES, VIDEO_TYPES[body.content_type]
    else:
        raise HTTPException(status.HTTP_415_UNSUPPORTED_MEDIA_TYPE, "Unsupported file type")
    if body.size > limit:
        raise HTTPException(
            413, f"File too large (max {limit // MB} MB)"
        )
    # Server-chosen key: the client never controls the path or file name.
    key = f"uploads/{uuid.uuid4()}.{ext}"
    try:
        post = storage.presign_post(key, body.content_type, limit)
    except StorageNotConfiguredError as e:
        raise HTTPException(503, "Storage is not configured") from e
    return PresignOut(key=key, upload_url=post["url"], fields=post["fields"], max_bytes=limit)


@router.post("/complete", response_model=MediaOut, status_code=status.HTTP_201_CREATED)
async def complete(
    body: CompleteIn,
    _: User = Depends(current_user),
    session: AsyncSession = Depends(get_session),
    storage: Storage = Depends(_storage),
) -> MediaOut:
    """Called after the browser has uploaded to the presigned URL."""
    if not _KEY_RE.match(body.key):
        raise HTTPException(422, "Invalid upload key")
    size = await storage.size(body.key)
    if size is None:
        raise HTTPException(404, "Upload not found")

    media_id = uuid.uuid4()
    if body.key.endswith(".mp4"):
        # Videos are stored as uploaded; ffmpeg transcode + poster is a later worker job.
        if size > MAX_VIDEO_BYTES:
            await storage.delete(body.key)
            raise HTTPException(413, "File too large")
        media = Media(
            id=media_id,
            kind="video",
            storage_key=body.key,
            url=storage.public_url(body.key),
            alt_text=body.alt_text,
            status="published",
        )
    else:
        if size > MAX_IMAGE_BYTES:
            await storage.delete(body.key)
            raise HTTPException(413, "File too large")
        original = await storage.get(body.key)
        try:
            processed = await asyncio.to_thread(process_image, original, watermark=body.watermark)
        except ImageRejectedError as e:
            await storage.delete(body.key)  # never keep a file we couldn't validate
            raise HTTPException(422, str(e)) from e

        variants: dict[str, dict] = {}
        for v in processed.variants:
            vkey = f"media/{media_id}/w{v.width}.webp"
            await storage.put(vkey, v.data, "image/webp")
            variants[str(v.width)] = {
                "key": vkey,
                "url": storage.public_url(vkey),
                "width": v.width,
                "height": v.height,
            }
        largest = processed.variants[-1]
        await storage.delete(body.key)  # drop the un-watermarked, un-stripped original
        media = Media(
            id=media_id,
            kind="image",
            storage_key=f"media/{media_id}/w{largest.width}.webp",
            url=variants[str(largest.width)]["url"],
            width=processed.width,
            height=processed.height,
            alt_text=body.alt_text,
            variants=variants,
            status="published",
        )
    session.add(media)
    await session.commit()
    return _out(media)


@router.get("", response_model=list[MediaOut])
async def list_media(
    kind: Literal["image", "video"] | None = None,
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    _: User = Depends(current_user),
    session: AsyncSession = Depends(get_session),
) -> list[MediaOut]:
    q = select(Media).order_by(Media.created_at.desc()).limit(limit).offset(offset)
    if kind:
        q = q.where(Media.kind == kind)
    return [_out(m) for m in await session.scalars(q)]


@router.delete("/{media_id}", status_code=204)
async def delete_media(
    media_id: uuid.UUID,
    _: User = Depends(current_user),
    session: AsyncSession = Depends(get_session),
    storage: Storage = Depends(_storage),
) -> None:
    media = await session.get(Media, media_id)
    if media is None:
        raise HTTPException(404, "Media not found")
    if media.kind == "video":
        keys = [media.storage_key]
    else:
        keys = [v["key"] for v in (media.variants or {}).values()]
    await session.delete(media)
    # DB first: a dangling file is harmless, a dangling row is a broken image.
    await session.commit()
    for key in keys:
        await storage.delete(key)
