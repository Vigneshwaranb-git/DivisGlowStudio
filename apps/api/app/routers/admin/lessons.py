"""Recorded class lessons (owner). Videos go to the private bucket and are never public."""

import uuid
from datetime import datetime
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import Class, ClassLesson, User
from app.db.session import get_session
from app.routers.admin.common import audit
from app.routers.deps import owner_only
from app.services.storage import Storage, StorageNotConfiguredError, get_storage

router = APIRouter(prefix="/admin/lessons", tags=["admin-lessons"])
MAX_VIDEO_BYTES = 500 * 1024 * 1024


class LessonIn(BaseModel):
    class_id: uuid.UUID
    title: str = Field(min_length=2, max_length=200)
    description: str | None = Field(default=None, max_length=2000)
    sort_order: int = Field(default=0, ge=0, le=9999)
    is_published: bool = False


class LessonOut(LessonIn):
    id: uuid.UUID
    class_name: str
    has_video: bool
    updated_at: datetime | None


class PresignIn(BaseModel):
    content_type: Literal["video/mp4"]
    size: int = Field(gt=0)


class PresignOut(BaseModel):
    key: str
    upload_url: str
    fields: dict[str, str]
    max_bytes: int


class CompleteIn(BaseModel):
    key: str = Field(pattern=r"^lessons/[0-9a-f-]{36}\.mp4$")


def _out(lesson: ClassLesson, class_name: str) -> LessonOut:
    return LessonOut(
        id=lesson.id,
        class_id=lesson.class_id,
        title=lesson.title,
        description=lesson.description,
        sort_order=lesson.sort_order,
        is_published=lesson.is_published,
        class_name=class_name,
        has_video=bool(lesson.video_key),
        updated_at=lesson.updated_at,
    )


async def _get(session: AsyncSession, lesson_id: uuid.UUID) -> ClassLesson:
    lesson = await session.get(ClassLesson, lesson_id)
    if lesson is None:
        raise HTTPException(404, "Lesson not found")
    return lesson


async def _class_name(session: AsyncSession, class_id: uuid.UUID) -> str:
    klass = await session.get(Class, class_id)
    if klass is None:
        raise HTTPException(422, "Class not found")
    return klass.name


@router.get("", response_model=list[LessonOut])
async def list_lessons(
    _: User = Depends(owner_only), session: AsyncSession = Depends(get_session)
) -> list[LessonOut]:
    rows = await session.execute(
        select(ClassLesson, Class.name)
        .join(Class, Class.id == ClassLesson.class_id)
        .order_by(Class.name, ClassLesson.sort_order, ClassLesson.created_at)
    )
    return [_out(lesson, name) for lesson, name in rows]


@router.post("", response_model=LessonOut, status_code=201)
async def create_lesson(
    body: LessonIn, user: User = Depends(owner_only), session: AsyncSession = Depends(get_session)
) -> LessonOut:
    name = await _class_name(session, body.class_id)
    if body.is_published:
        raise HTTPException(422, "Upload the video first, then publish")
    lesson = ClassLesson(**body.model_dump())
    session.add(lesson)
    await session.flush()
    audit(session, user, "lesson.create", "class_lesson", lesson.id, {"title": lesson.title})
    await session.commit()
    await session.refresh(lesson)
    return _out(lesson, name)


@router.put("/{lesson_id}", response_model=LessonOut)
async def update_lesson(
    lesson_id: uuid.UUID,
    body: LessonIn,
    user: User = Depends(owner_only),
    session: AsyncSession = Depends(get_session),
) -> LessonOut:
    lesson = await _get(session, lesson_id)
    name = await _class_name(session, body.class_id)
    if body.is_published and not lesson.video_key:
        raise HTTPException(422, "Upload the video first, then publish")
    for k, v in body.model_dump().items():
        setattr(lesson, k, v)
    audit(session, user, "lesson.update", "class_lesson", lesson.id, {"live": lesson.is_published})
    await session.commit()
    await session.refresh(lesson)
    return _out(lesson, name)


@router.post("/{lesson_id}/video/presign", response_model=PresignOut)
async def presign_video(
    lesson_id: uuid.UUID,
    body: PresignIn,
    _: User = Depends(owner_only),
    session: AsyncSession = Depends(get_session),
    storage: Storage = Depends(get_storage),
) -> PresignOut:
    await _get(session, lesson_id)
    if body.size > MAX_VIDEO_BYTES:
        raise HTTPException(413, "Video too large (max 500 MB)")
    key = f"lessons/{uuid.uuid4()}.mp4"  # server-chosen key
    try:
        post = storage.presign_private_post(key, body.content_type, MAX_VIDEO_BYTES)
    except StorageNotConfiguredError as e:
        raise HTTPException(503, "Storage is not configured") from e
    return PresignOut(key=key, upload_url=post["url"], fields=post["fields"], max_bytes=MAX_VIDEO_BYTES)


@router.post("/{lesson_id}/video/complete", response_model=LessonOut)
async def complete_video(
    lesson_id: uuid.UUID,
    body: CompleteIn,
    user: User = Depends(owner_only),
    session: AsyncSession = Depends(get_session),
    storage: Storage = Depends(get_storage),
) -> LessonOut:
    lesson = await _get(session, lesson_id)
    size = await storage.private_size(body.key)
    if size is None:
        raise HTTPException(404, "Upload not found")
    if size > MAX_VIDEO_BYTES:
        await storage.private_delete(body.key)
        raise HTTPException(413, "Video too large")
    old = lesson.video_key
    lesson.video_key = body.key
    audit(session, user, "lesson.video", "class_lesson", lesson.id, None)
    await session.commit()
    if old and old != body.key:
        await storage.private_delete(old)
    await session.refresh(lesson)
    return _out(lesson, await _class_name(session, lesson.class_id))


@router.delete("/{lesson_id}", status_code=204)
async def delete_lesson(
    lesson_id: uuid.UUID,
    user: User = Depends(owner_only),
    session: AsyncSession = Depends(get_session),
    storage: Storage = Depends(get_storage),
) -> None:
    lesson = await _get(session, lesson_id)
    key = lesson.video_key
    audit(session, user, "lesson.delete", "class_lesson", lesson.id, {"title": lesson.title})
    await session.delete(lesson)
    await session.commit()
    if key:
        await storage.private_delete(key)
