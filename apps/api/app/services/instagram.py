"""Instagram API with Instagram Login (business/creator accounts), graph.instagram.com.

- sync_posts(): pull the latest posts and copy their media into our own storage (Instagram CDN
  URLs expire), keeping the newest N.
- refresh_token_if_needed(): long-lived tokens last 60 days and must be refreshed (>= 24h old,
  not yet expired). The refreshed token replaces the stored one.

Tokens are stored encrypted (Fernet). The env token (INSTAGRAM_ACCESS_TOKEN) is used only to
bootstrap; afterwards the DB copy rotates. An owner can paste a new token in the admin.
"""

import base64
import hashlib
import logging
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from urllib.parse import urlparse

import httpx
from cryptography.fernet import Fernet, InvalidToken
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.db.models import InstagramAccount, InstagramPost, Media
from app.services.images import ImageRejectedError
from app.services.media_store import delete_media_files, store_image
from app.services.storage import Storage

log = logging.getLogger(__name__)

FIELDS = "id,caption,media_type,media_url,thumbnail_url,permalink,timestamp"
ALLOWED_MEDIA_HOST_SUFFIXES = (".cdninstagram.com", ".fbcdn.net")
MAX_DOWNLOAD_BYTES = 15 * 1024 * 1024
REFRESH_WITHIN = timedelta(days=20)
MIN_TOKEN_AGE = timedelta(hours=24)
TOKEN_LIFETIME_FALLBACK = timedelta(days=60)


class InstagramError(Exception):
    pass


class InstagramAuthError(InstagramError):
    """The token is invalid/expired: a human must paste a new one."""


class InstagramNotConfiguredError(InstagramError):
    pass


# --- token encryption -------------------------------------------------------------------------


def _fernet() -> Fernet:
    s = get_settings()
    if s.instagram_token_encryption_key:
        return Fernet(s.instagram_token_encryption_key.encode())
    derived = hashlib.sha256(f"instagram-token:{s.jwt_secret}".encode()).digest()
    return Fernet(base64.urlsafe_b64encode(derived))


def encrypt_token(token: str) -> str:
    return _fernet().encrypt(token.encode()).decode()


def decrypt_token(blob: str) -> str:
    try:
        return _fernet().decrypt(blob.encode()).decode()
    except InvalidToken as e:
        raise InstagramError("Stored Instagram token cannot be decrypted (key changed?)") from e


# --- API client -------------------------------------------------------------------------------


class InstagramClient:
    def __init__(self, token: str, transport: httpx.AsyncBaseTransport | None = None):
        s = get_settings()
        base = s.instagram_api_base.rstrip("/")
        self.base = f"{base}/{s.instagram_api_version}" if s.instagram_api_version else base
        self.token = token
        self._http = httpx.AsyncClient(timeout=20, transport=transport, follow_redirects=False)

    async def __aenter__(self) -> "InstagramClient":
        return self

    async def __aexit__(self, *exc) -> None:
        await self._http.aclose()

    async def _get(self, path: str, params: dict) -> dict:
        try:
            r = await self._http.get(f"{self.base}/{path}", params=params)
        except httpx.HTTPError as e:
            raise InstagramError(f"Instagram request failed: {e.__class__.__name__}") from e
        if r.status_code != 200:
            err = {}
            try:
                err = r.json().get("error", {})
            except ValueError:
                pass
            msg = err.get("message", f"HTTP {r.status_code}")
            if r.status_code in (401, 403) or err.get("code") == 190:
                raise InstagramAuthError(msg)
            raise InstagramError(msg)
        return r.json()

    async def me(self) -> dict:
        return await self._get("me", {"fields": "user_id,username", "access_token": self.token})

    async def media(self, limit: int) -> list[dict]:
        data = await self._get(
            "me/media", {"fields": FIELDS, "limit": limit, "access_token": self.token}
        )
        return list(data.get("data", []))

    async def refresh(self) -> dict:
        return await self._get(
            "refresh_access_token",
            {"grant_type": "ig_refresh_token", "access_token": self.token},
        )

    async def download(self, url: str) -> bytes:
        """Fetch media bytes, only from Instagram's CDN hosts, with a size cap."""
        parsed = urlparse(url)
        host = parsed.hostname or ""
        if parsed.scheme != "https" or not host.endswith(ALLOWED_MEDIA_HOST_SUFFIXES):
            raise InstagramError(f"Refusing to download from untrusted host: {host or 'unknown'}")
        try:
            async with self._http.stream("GET", url) as r:
                if r.status_code != 200:
                    raise InstagramError(f"Media download failed: HTTP {r.status_code}")
                buf = bytearray()
                async for chunk in r.aiter_bytes():
                    buf.extend(chunk)
                    if len(buf) > MAX_DOWNLOAD_BYTES:
                        raise InstagramError("Media file too large")
                return bytes(buf)
        except httpx.HTTPError as e:
            raise InstagramError(f"Media download failed: {e.__class__.__name__}") from e


# --- account / token state ---------------------------------------------------------------------


async def get_account(session: AsyncSession) -> InstagramAccount | None:
    return await session.get(InstagramAccount, "primary")


async def set_token(
    session: AsyncSession,
    token: str,
    *,
    expires_in: int | None = None,
    transport: httpx.AsyncBaseTransport | None = None,
) -> InstagramAccount:
    """Validate a token against the API and store it (encrypted). Raises InstagramError."""
    async with InstagramClient(token, transport) as ig:
        me = await ig.me()
    now = datetime.now(UTC)
    acct = await get_account(session)
    if acct is None:
        acct = InstagramAccount(key="primary")
        session.add(acct)
    acct.access_token_enc = encrypt_token(token)
    acct.username = me.get("username")
    acct.ig_user_id = str(me.get("user_id") or me.get("id") or "") or None
    acct.token_refreshed_at = now
    acct.token_expires_at = now + timedelta(seconds=expires_in) if expires_in else None
    acct.last_error = None
    await session.flush()
    return acct


async def load_token(
    session: AsyncSession, transport: httpx.AsyncBaseTransport | None = None
) -> tuple[InstagramAccount, str]:
    acct = await get_account(session)
    if acct and acct.access_token_enc:
        return acct, decrypt_token(acct.access_token_enc)
    bootstrap = get_settings().instagram_access_token
    if not bootstrap:
        raise InstagramNotConfiguredError("INSTAGRAM_ACCESS_TOKEN is not set")
    acct = await set_token(session, bootstrap, transport=transport)
    return acct, bootstrap


async def refresh_token_if_needed(
    session: AsyncSession,
    *,
    force: bool = False,
    now: datetime | None = None,
    transport: httpx.AsyncBaseTransport | None = None,
) -> str:
    """Returns: refreshed | not_needed | too_new | expired | not_configured | error."""
    now = now or datetime.now(UTC)
    try:
        acct, token = await load_token(session, transport)
    except InstagramNotConfiguredError:
        return "not_configured"
    except InstagramAuthError as e:
        return await _record_error(session, None, f"Token rejected: {e}")
    except InstagramError as e:
        return await _record_error(session, None, str(e))

    if acct.token_expires_at and acct.token_expires_at <= now:
        acct.last_error = "Instagram token expired: paste a new token in the admin"
        await session.commit()
        return "expired"
    if (
        not force
        and acct.token_expires_at
        and acct.token_expires_at - now > REFRESH_WITHIN
    ):
        return "not_needed"
    age_start = acct.token_refreshed_at or acct.created_at
    if age_start and now - age_start < MIN_TOKEN_AGE and not force:
        return "too_new"  # the API refuses tokens younger than 24h
    try:
        async with InstagramClient(token, transport) as ig:
            data = await ig.refresh()
    except InstagramAuthError as e:
        return await _record_error(session, acct, f"Token refresh rejected: {e}")
    except InstagramError as e:
        return await _record_error(session, acct, f"Token refresh failed: {e}")
    new_token = data.get("access_token") or token
    expires_in = int(data.get("expires_in") or TOKEN_LIFETIME_FALLBACK.total_seconds())
    acct.access_token_enc = encrypt_token(new_token)
    acct.token_refreshed_at = now
    acct.token_expires_at = now + timedelta(seconds=expires_in)
    acct.last_error = None
    await session.commit()
    return "refreshed"


async def _record_error(session: AsyncSession, acct: InstagramAccount | None, msg: str) -> str:
    log.warning("instagram: %s", msg)
    if acct is None:
        acct = await get_account(session)
    if acct is not None:
        acct.last_error = msg
        acct.last_sync_status = "error"
        await session.commit()
    return "error"


# --- sync --------------------------------------------------------------------------------------


@dataclass
class SyncResult:
    status: str = "ok"
    created: int = 0
    updated: int = 0
    pruned: int = 0
    failed: int = 0
    errors: list[str] = field(default_factory=list)


def _parse_ts(value: str | None) -> datetime | None:
    if not value:
        return None
    try:
        # Instagram returns e.g. 2026-11-01T10:20:30+0000 (no colon in the offset)
        return datetime.strptime(value, "%Y-%m-%dT%H:%M:%S%z")
    except ValueError:
        try:
            return datetime.fromisoformat(value.replace("Z", "+00:00"))
        except ValueError:
            return None


def _image_url(item: dict) -> str | None:
    if item.get("media_type") == "VIDEO":
        return item.get("thumbnail_url")
    return item.get("media_url") or item.get("thumbnail_url")


async def sync_posts(
    session: AsyncSession,
    storage: Storage,
    *,
    transport: httpx.AsyncBaseTransport | None = None,
    limit: int | None = None,
) -> SyncResult:
    result = SyncResult()
    limit = limit or get_settings().instagram_sync_limit
    try:
        acct, token = await load_token(session, transport)
    except InstagramNotConfiguredError:
        result.status = "not_configured"
        return result
    except InstagramError as e:
        await _record_error(session, None, str(e))
        result.status, result.errors = "error", [str(e)]
        return result

    try:
        async with InstagramClient(token, transport) as ig:
            items = await ig.media(limit)
            await _apply_items(session, storage, ig, items, result)
    except InstagramAuthError as e:
        msg = f"Instagram token rejected: {e}. Paste a new token in the admin."
        await session.rollback()
        await _record_error(session, None, msg)
        result.status, result.errors = "error", [msg]
        return result
    except InstagramError as e:
        await session.rollback()
        await _record_error(session, None, str(e))
        result.status, result.errors = "error", [str(e)]
        return result

    acct_now = await get_account(session)
    if acct_now is not None:
        acct = acct_now
        acct.last_sync_at = datetime.now(UTC)
        acct.last_sync_status = "ok"
        acct.last_error = "; ".join(result.errors[:3]) if result.errors else None
    await session.commit()
    return result


async def _apply_items(
    session: AsyncSession,
    storage: Storage,
    ig: InstagramClient,
    items: list[dict],
    result: SyncResult,
) -> None:
    now = datetime.now(UTC)
    seen: set[str] = set()
    for item in items:
        iid = str(item.get("id") or "")
        permalink = item.get("permalink")
        if not iid or not permalink:
            continue
        seen.add(iid)
        post = await session.scalar(select(InstagramPost).where(InstagramPost.instagram_id == iid))
        is_new = post is None
        if post is None:
            post = InstagramPost(instagram_id=iid, source="sync")
            session.add(post)
        post.caption = item.get("caption")
        post.media_type = item.get("media_type") or "IMAGE"
        post.permalink = permalink
        post.posted_at = _parse_ts(item.get("timestamp"))
        post.synced_at = now

        if post.media_id is None:  # copy the image once; later syncs only refresh the text
            url = _image_url(item)
            try:
                if not url:
                    raise InstagramError("post has no image url")
                data = await ig.download(url)
                media = await store_image(storage, data, watermark=False, alt_text=_alt(item))
                session.add(media)
                await session.flush()
                post.media_id = media.id
            except (InstagramError, ImageRejectedError) as e:
                result.failed += 1
                result.errors.append(f"{iid}: {e}")
                if is_new:  # no image, no tile: don't store a broken post
                    session.expunge(post)
                    continue
        if is_new:
            result.created += 1
        else:
            result.updated += 1
    await session.flush()

    if seen:  # never prune on an empty/failed response
        result.pruned = await _prune(session, storage, seen)


async def _prune(session: AsyncSession, storage: Storage, keep_ids: set[str]) -> int:
    stale = list(
        await session.scalars(
            select(InstagramPost).where(
                InstagramPost.source == "sync",
                InstagramPost.is_pinned.is_(False),
                InstagramPost.instagram_id.not_in(keep_ids),
            )
        )
    )
    for post in stale:
        media = await session.get(Media, post.media_id) if post.media_id else None
        await session.delete(post)
        if media is not None:
            await session.flush()
            await session.delete(media)
            await delete_media_files(storage, media)
    return len(stale)


def _alt(item: dict) -> str:
    caption = (item.get("caption") or "").strip().replace("\n", " ")
    return (caption[:200] or "Instagram post from Divi's Glow Studio")
