"""Student area: sign in with a booking reference + phone number, watch lessons of the classes you are enrolled in.

No password to forget: the same proof the booking-status page uses. Videos are private and served by short-lived
signed links, and only to a student with a confirmed (or completed) booking on that class.
"""

import hmac
import uuid

import jwt
from fastapi import APIRouter, Cookie, Depends, HTTPException, Request, Response
from pydantic import BaseModel, field_validator
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.ratelimit import limiter
from app.core.security import create_token, decode_token
from app.db.models import Booking, Class, ClassBatch, ClassLesson, Customer
from app.db.session import get_session
from app.schemas.enquiry import normalize_phone
from app.services.storage import Storage, get_storage

router = APIRouter(prefix="/student", tags=["student"])
STUDENT_COOKIE = "dgs_student"
ENROLLED = ("confirmed", "completed")


class LoginIn(BaseModel):
    ref_code: str
    phone: str

    @field_validator("phone")
    @classmethod
    def ok(cls, v: str) -> str:
        return normalize_phone(v)


class Me(BaseModel):
    name: str


class LessonOut(BaseModel):
    id: uuid.UUID
    title: str
    description: str | None
    has_video: bool


class CourseOut(BaseModel):
    class_id: uuid.UUID
    name: str
    lessons: list[LessonOut]


class VideoOut(BaseModel):
    url: str
    expires_in: int


async def current_student(
    token: str | None = Cookie(default=None, alias=STUDENT_COOKIE),
    session: AsyncSession = Depends(get_session),
) -> Customer:
    if not token:
        raise HTTPException(401, "Please sign in")
    try:
        payload = decode_token(token, "student")
    except jwt.PyJWTError as exc:
        raise HTTPException(401, "Please sign in again") from exc
    customer = await session.get(Customer, uuid.UUID(payload["sub"]))
    if customer is None:
        raise HTTPException(401, "Please sign in again")
    return customer


async def enrolled_class_ids(session: AsyncSession, customer: Customer) -> set[uuid.UUID]:
    rows = await session.scalars(
        select(ClassBatch.class_id)
        .join(Booking, Booking.class_batch_id == ClassBatch.id)
        .where(
            Booking.customer_id == customer.id,
            Booking.booking_type == "class",
            Booking.status.in_(ENROLLED),
        )
    )
    return set(rows)


@router.post("/login", response_model=Me)
@limiter.limit("10/minute")
async def login(
    request: Request,
    body: LoginIn,
    response: Response,
    session: AsyncSession = Depends(get_session),
) -> Me:
    row = (
        await session.execute(
            select(Booking, Customer)
            .join(Customer, Customer.id == Booking.customer_id)
            .where(Booking.ref_code == body.ref_code.strip().upper())
        )
    ).first()
    # one answer for every failure, so references and numbers cannot be probed
    if (
        row is None
        or not hmac.compare_digest(row[1].phone, body.phone)
        or row[0].booking_type != "class"
        or row[0].status not in ENROLLED
    ):
        raise HTTPException(401, "We could not find a confirmed class booking with those details")
    customer = row[1]
    s = get_settings()
    response.set_cookie(
        STUDENT_COOKIE,
        create_token(str(customer.id), "student", "student"),
        max_age=7 * 86400,
        httponly=True,
        secure=s.is_production,
        samesite="lax",
        path="/",
        domain=s.cookie_domain or None,
    )
    return Me(name=customer.name)


@router.post("/logout", status_code=204)
async def logout(response: Response) -> None:
    response.delete_cookie(STUDENT_COOKIE, path="/", domain=get_settings().cookie_domain or None)


@router.get("/me", response_model=Me)
async def me(customer: Customer = Depends(current_student)) -> Me:
    return Me(name=customer.name)


@router.get("/classes", response_model=list[CourseOut])
async def my_classes(
    customer: Customer = Depends(current_student), session: AsyncSession = Depends(get_session)
) -> list[CourseOut]:
    ids = await enrolled_class_ids(session, customer)
    if not ids:
        return []
    classes = list(await session.scalars(select(Class).where(Class.id.in_(ids)).order_by(Class.name)))
    lessons = list(
        await session.scalars(
            select(ClassLesson)
            .where(ClassLesson.class_id.in_(ids), ClassLesson.is_published.is_(True))
            .order_by(ClassLesson.sort_order, ClassLesson.created_at)
        )
    )
    return [
        CourseOut(
            class_id=c.id,
            name=c.name,
            lessons=[
                LessonOut(
                    id=lesson.id,
                    title=lesson.title,
                    description=lesson.description,
                    has_video=bool(lesson.video_key),
                )
                for lesson in lessons
                if lesson.class_id == c.id
            ],
        )
        for c in classes
    ]


@router.get("/lessons/{lesson_id}/video", response_model=VideoOut)
async def lesson_video(
    lesson_id: uuid.UUID,
    customer: Customer = Depends(current_student),
    session: AsyncSession = Depends(get_session),
    storage: Storage = Depends(get_storage),
) -> VideoOut:
    lesson = await session.get(ClassLesson, lesson_id)
    ok = (
        lesson is not None
        and lesson.is_published
        and lesson.video_key
        and lesson.class_id in await enrolled_class_ids(session, customer)
    )
    if not ok or lesson is None or lesson.video_key is None:
        raise HTTPException(404, "Lesson not found")
    return VideoOut(url=storage.private_get_url(lesson.video_key, 600), expires_in=600)
