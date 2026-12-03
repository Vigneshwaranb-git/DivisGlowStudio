"""Staff accounts and roles (owner only)."""

import uuid
from datetime import datetime
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, EmailStr, Field, field_validator
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import hash_password
from app.db.models import User
from app.db.session import get_session
from app.routers.admin.common import audit
from app.routers.deps import owner_only

router = APIRouter(prefix="/admin/users", tags=["admin-users"])
MIN_PASSWORD = 12


def _strong(pw: str, email: str | None = None) -> str:
    if len(pw) < MIN_PASSWORD:
        raise ValueError(f"Password must be at least {MIN_PASSWORD} characters")
    if email and pw.lower() == email.lower():
        raise ValueError("Password can't be your email")
    return pw


class UserOut(BaseModel):
    id: uuid.UUID
    name: str
    email: str
    phone: str | None
    role: str
    is_active: bool
    last_login_at: datetime | None
    two_factor: bool = False


class UserIn(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    email: EmailStr
    phone: str | None = Field(default=None, max_length=20)
    role: Literal["owner", "staff"] = "staff"
    password: str

    @field_validator("password")
    @classmethod
    def pw(cls, v: str) -> str:
        return _strong(v)


class UserPatch(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=120)
    phone: str | None = Field(default=None, max_length=20)
    role: Literal["owner", "staff"] | None = None
    is_active: bool | None = None
    password: str | None = None

    @field_validator("password")
    @classmethod
    def pw(cls, v: str | None) -> str | None:
        return _strong(v) if v is not None else v


def _out(u: User) -> UserOut:
    return UserOut(
        id=u.id,
        name=u.name,
        email=u.email,
        phone=u.phone,
        role=u.role,
        is_active=u.is_active,
        last_login_at=u.last_login_at,
        two_factor=u.totp_enabled,
    )


async def _active_owners(session: AsyncSession) -> int:
    return int(
        await session.scalar(
            select(func.count())
            .select_from(User)
            .where(User.role == "owner", User.is_active.is_(True))
        )
        or 0
    )


@router.get("", response_model=list[UserOut])
async def list_users(_: User = Depends(owner_only), session: AsyncSession = Depends(get_session)):
    return [_out(u) for u in await session.scalars(select(User).order_by(User.created_at))]


@router.post("", response_model=UserOut, status_code=201)
async def create_user(
    body: UserIn, actor: User = Depends(owner_only), session: AsyncSession = Depends(get_session)
):
    email = body.email.lower()
    if await session.scalar(select(User.id).where(User.email == email)):
        raise HTTPException(409, "A user with that email already exists")
    u = User(
        name=body.name,
        email=email,
        phone=body.phone,
        role=body.role,
        password_hash=hash_password(body.password),
    )
    session.add(u)
    await session.flush()
    audit(session, actor, "user.create", "user", u.id, {"email": email, "role": u.role})
    await session.commit()
    return _out(u)


@router.patch("/{user_id}", response_model=UserOut)
async def update_user(
    user_id: uuid.UUID,
    body: UserPatch,
    actor: User = Depends(owner_only),
    session: AsyncSession = Depends(get_session),
):
    u = await session.get(User, user_id)
    if u is None:
        raise HTTPException(404, "User not found")
    patch = body.model_dump(exclude_unset=True)
    losing_owner = (
        u.role == "owner"
        and u.is_active
        and (patch.get("role") == "staff" or patch.get("is_active") is False)
    )
    if losing_owner and await _active_owners(session) <= 1:
        raise HTTPException(409, "There must always be at least one active owner")
    if u.id == actor.id and patch.get("is_active") is False:
        raise HTTPException(409, "You can't deactivate your own account")
    if "password" in patch:
        _strong(patch["password"], u.email)
        u.password_hash = hash_password(patch.pop("password"))
    for k, v in patch.items():
        setattr(u, k, v)
    audit(
        session,
        actor,
        "user.update",
        "user",
        u.id,
        {
            k: ("***" if k == "password" else v)
            for k, v in body.model_dump(exclude_unset=True).items()
        },
    )
    await session.commit()
    return _out(u)


@router.post("/{user_id}/2fa/reset", response_model=UserOut)
async def reset_two_factor(
    user_id: uuid.UUID,
    actor: User = Depends(owner_only),
    session: AsyncSession = Depends(get_session),
):
    """For a teammate who lost their phone and recovery codes: they can set 2FA up again."""
    u = await session.get(User, user_id)
    if u is None:
        raise HTTPException(404, "User not found")
    u.totp_enabled, u.totp_secret_enc, u.totp_last_step, u.recovery_codes = False, None, None, None
    audit(session, actor, "2fa.reset", "user", u.id, {"email": u.email})
    await session.commit()
    return _out(u)
