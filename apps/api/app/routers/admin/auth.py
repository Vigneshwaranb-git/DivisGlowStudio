from datetime import UTC, datetime

import jwt
from fastapi import APIRouter, Cookie, Depends, HTTPException, Request, Response, status
from pydantic import BaseModel, EmailStr
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.ratelimit import limiter
from app.core.security import create_token, decode_token, hash_password, verify_password
from app.db.models import User
from app.db.session import get_session
from app.routers.deps import ACCESS_COOKIE, REFRESH_COOKIE, current_user

router = APIRouter(prefix="/admin/auth", tags=["admin-auth"])

# Verified against when the email is unknown, so response time doesn't reveal valid emails.
_DUMMY_HASH = hash_password("not-a-real-password")


class LoginIn(BaseModel):
    email: EmailStr
    password: str


class UserOut(BaseModel):
    id: str
    name: str
    email: str
    role: str


def _set_cookies(response: Response, user: User) -> None:
    s = get_settings()
    secure = s.is_production
    response.set_cookie(
        ACCESS_COOKIE,
        create_token(str(user.id), user.role, "access"),
        max_age=s.access_token_minutes * 60,
        httponly=True,
        secure=secure,
        samesite="lax",
        path="/",
        domain=s.cookie_domain or None,
    )
    response.set_cookie(
        REFRESH_COOKIE,
        create_token(str(user.id), user.role, "refresh"),
        max_age=s.refresh_token_days * 86400,
        httponly=True,
        secure=secure,
        samesite="lax",
        path="/api/v1/admin/auth",
        domain=s.cookie_domain or None,
    )


@router.post("/login", response_model=UserOut)
@limiter.limit("5/minute")
async def login(
    request: Request,
    body: LoginIn,
    response: Response,
    session: AsyncSession = Depends(get_session),
) -> UserOut:
    user = await session.scalar(select(User).where(User.email == body.email.lower()))
    ok = verify_password(body.password, user.password_hash if user else _DUMMY_HASH)
    if not user or not ok or not user.is_active:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Invalid credentials")
    user.last_login_at = datetime.now(UTC)
    await session.commit()
    _set_cookies(response, user)
    return UserOut(id=str(user.id), name=user.name, email=user.email, role=user.role)


@router.post("/refresh", response_model=UserOut)
async def refresh(
    response: Response,
    refresh_token: str | None = Cookie(default=None, alias=REFRESH_COOKIE),
    session: AsyncSession = Depends(get_session),
) -> UserOut:
    if not refresh_token:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "No refresh token")
    try:
        payload = decode_token(refresh_token, "refresh")
    except jwt.PyJWTError as exc:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Invalid token") from exc
    user = await session.scalar(select(User).where(User.id == payload["sub"]))
    if user is None or not user.is_active:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Inactive user")
    _set_cookies(response, user)
    return UserOut(id=str(user.id), name=user.name, email=user.email, role=user.role)


@router.post("/logout", status_code=204)
async def logout(response: Response) -> None:
    domain = get_settings().cookie_domain or None
    response.delete_cookie(ACCESS_COOKIE, path="/", domain=domain)
    response.delete_cookie(REFRESH_COOKIE, path="/api/v1/admin/auth", domain=domain)


@router.get("/me", response_model=UserOut)
async def me(user: User = Depends(current_user)) -> UserOut:
    return UserOut(id=str(user.id), name=user.name, email=user.email, role=user.role)
