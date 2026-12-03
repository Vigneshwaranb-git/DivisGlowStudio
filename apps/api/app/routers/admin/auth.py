from datetime import UTC, datetime

import jwt
from fastapi import APIRouter, Cookie, Depends, HTTPException, Request, Response, status
from pydantic import BaseModel, EmailStr, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core import crypto, totp
from app.core.config import get_settings
from app.core.ratelimit import limiter
from app.core.security import create_token, decode_token, hash_password, verify_password
from app.db.models import User
from app.db.session import get_session
from app.routers.admin.common import audit
from app.routers.deps import ACCESS_COOKIE, REFRESH_COOKIE, current_user

router = APIRouter(prefix="/admin/auth", tags=["admin-auth"])

# Verified against when the email is unknown, so response time doesn't reveal valid emails.
_DUMMY_HASH = hash_password("not-a-real-password")
_PURPOSE = "totp-secret"
_ISSUER = "Divi's Glow Studio"


class LoginIn(BaseModel):
    email: EmailStr
    password: str


class UserOut(BaseModel):
    id: str
    name: str
    email: str
    role: str


class LoginOut(BaseModel):
    """Either a signed-in user, or `mfa_required` plus a short-lived token to finish with /login/2fa."""

    mfa_required: bool = False
    mfa_token: str | None = None
    id: str | None = None
    name: str | None = None
    email: str | None = None
    role: str | None = None


def _user_out(user: User) -> UserOut:
    return UserOut(id=str(user.id), name=user.name, email=user.email, role=user.role)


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


@router.post("/login", response_model=LoginOut)
@limiter.limit("5/minute")
async def login(
    request: Request,
    body: LoginIn,
    response: Response,
    session: AsyncSession = Depends(get_session),
) -> LoginOut:
    user = await session.scalar(select(User).where(User.email == body.email.lower()))
    ok = verify_password(body.password, user.password_hash if user else _DUMMY_HASH)
    if not user or not ok or not user.is_active:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Invalid credentials")
    if user.totp_enabled:
        # Password is right but no session yet: the second step proves possession of the authenticator.
        return LoginOut(mfa_required=True, mfa_token=create_token(str(user.id), user.role, "mfa"))
    user.last_login_at = datetime.now(UTC)
    await session.commit()
    _set_cookies(response, user)
    return LoginOut(**_user_out(user).model_dump())


class Login2FAIn(BaseModel):
    mfa_token: str
    code: str = Field(min_length=6, max_length=20)


def _check_second_factor(user: User, code: str) -> bool:
    """True if `code` is a valid authenticator code (not replayed) or an unused recovery code. Mutates the user."""
    secret = crypto.decrypt(_PURPOSE, user.totp_secret_enc) if user.totp_secret_enc else None
    if secret:
        step = totp.verify(secret, code, last_step=user.totp_last_step)
        if step is not None:
            user.totp_last_step = step
            return True
    remaining = totp.consume_recovery(user.recovery_codes, code)
    if remaining is not None:
        user.recovery_codes = remaining
        return True
    return False


@router.post("/login/2fa", response_model=UserOut)
@limiter.limit("5/minute")
async def login_2fa(
    request: Request,
    body: Login2FAIn,
    response: Response,
    session: AsyncSession = Depends(get_session),
) -> UserOut:
    try:
        payload = decode_token(body.mfa_token, "mfa")
    except jwt.PyJWTError as exc:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Sign in again") from exc
    user = await session.scalar(select(User).where(User.id == payload["sub"]))
    if user is None or not user.is_active or not user.totp_enabled:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Sign in again")
    if not _check_second_factor(user, body.code):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "That code is not valid")
    user.last_login_at = datetime.now(UTC)
    await session.commit()
    _set_cookies(response, user)
    return _user_out(user)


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
    return _user_out(user)


@router.post("/logout", status_code=204)
async def logout(response: Response) -> None:
    domain = get_settings().cookie_domain or None
    response.delete_cookie(ACCESS_COOKIE, path="/", domain=domain)
    response.delete_cookie(REFRESH_COOKIE, path="/api/v1/admin/auth", domain=domain)


@router.get("/me", response_model=UserOut)
async def me(user: User = Depends(current_user)) -> UserOut:
    return _user_out(user)


# --- two-factor setup (any signed-in user manages their own) ---------------------------------------------


class TwoFactorStatus(BaseModel):
    enabled: bool
    recovery_codes_left: int


class TwoFactorSetup(BaseModel):
    secret: str
    otpauth_uri: str


class EnableIn(BaseModel):
    code: str = Field(min_length=6, max_length=10)


class RecoveryCodes(BaseModel):
    recovery_codes: list[str]


class DisableIn(BaseModel):
    password: str
    code: str = Field(min_length=6, max_length=20)


@router.get("/2fa", response_model=TwoFactorStatus)
async def two_factor_status(user: User = Depends(current_user)) -> TwoFactorStatus:
    return TwoFactorStatus(
        enabled=user.totp_enabled, recovery_codes_left=len(user.recovery_codes or [])
    )


@router.post("/2fa/setup", response_model=TwoFactorSetup)
async def two_factor_setup(
    user: User = Depends(current_user), session: AsyncSession = Depends(get_session)
) -> TwoFactorSetup:
    if user.totp_enabled:
        raise HTTPException(
            409, "Two-factor sign-in is already on. Turn it off first to set it up again."
        )
    secret = totp.new_secret()
    user.totp_secret_enc = crypto.encrypt(
        _PURPOSE, secret
    )  # pending until the first code is confirmed
    await session.commit()
    return TwoFactorSetup(secret=secret, otpauth_uri=totp.otpauth_uri(secret, user.email, _ISSUER))


@router.post("/2fa/enable", response_model=RecoveryCodes)
@limiter.limit("10/minute")
async def two_factor_enable(
    request: Request,
    body: EnableIn,
    user: User = Depends(current_user),
    session: AsyncSession = Depends(get_session),
) -> RecoveryCodes:
    if user.totp_enabled:
        raise HTTPException(409, "Two-factor sign-in is already on")
    secret = crypto.decrypt(_PURPOSE, user.totp_secret_enc) if user.totp_secret_enc else None
    if not secret:
        raise HTTPException(409, "Start the setup first")
    step = totp.verify(secret, body.code)
    if step is None:
        raise HTTPException(
            422, "That code is not valid. Check the time on your phone and try the next code."
        )
    codes = totp.new_recovery_codes()
    user.totp_enabled = True
    user.totp_last_step = step
    user.recovery_codes = [totp.hash_recovery(c) for c in codes]
    audit(session, user, "2fa.enable", "user", user.id)
    await session.commit()
    return RecoveryCodes(recovery_codes=codes)  # shown once; only hashes are stored


@router.post("/2fa/disable", status_code=204)
@limiter.limit("10/minute")
async def two_factor_disable(
    request: Request,
    body: DisableIn,
    user: User = Depends(current_user),
    session: AsyncSession = Depends(get_session),
) -> None:
    if not user.totp_enabled:
        return
    if not verify_password(body.password, user.password_hash) or not _check_second_factor(
        user, body.code
    ):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Password or code is not correct")
    user.totp_enabled, user.totp_secret_enc, user.totp_last_step, user.recovery_codes = (
        False,
        None,
        None,
        None,
    )
    audit(session, user, "2fa.disable", "user", user.id)
    await session.commit()
