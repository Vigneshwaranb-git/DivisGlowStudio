"""API keys for the agent API (owner only). The secret is shown once, at creation."""

import uuid
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import ApiKey, User
from app.db.session import get_session
from app.routers.admin.common import audit
from app.routers.deps import owner_only
from app.services import agent_keys

router = APIRouter(prefix="/admin/api-keys", tags=["admin-api-keys"])


class KeyIn(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    scopes: list[str] = Field(min_length=1, max_length=len(agent_keys.SCOPES))


class KeyOut(BaseModel):
    id: uuid.UUID
    name: str
    key_prefix: str
    scopes: list[str]
    is_active: bool
    last_used_at: datetime | None
    created_at: datetime


class KeyCreated(KeyOut):
    key: str  # shown once


def _out(k: ApiKey) -> KeyOut:
    return KeyOut(
        id=k.id,
        name=k.name,
        key_prefix=k.key_prefix,
        scopes=k.scopes,
        is_active=k.is_active,
        last_used_at=k.last_used_at,
        created_at=k.created_at,
    )


@router.get("/scopes")
async def scopes(_: User = Depends(owner_only)) -> dict[str, str]:
    return agent_keys.SCOPES


@router.get("", response_model=list[KeyOut])
async def list_keys(
    _: User = Depends(owner_only), session: AsyncSession = Depends(get_session)
) -> list[KeyOut]:
    rows = await session.scalars(select(ApiKey).order_by(ApiKey.created_at.desc()))
    return [_out(k) for k in rows]


@router.post("", response_model=KeyCreated, status_code=201)
async def create_key(
    body: KeyIn, user: User = Depends(owner_only), session: AsyncSession = Depends(get_session)
) -> KeyCreated:
    bad = sorted(set(body.scopes) - set(agent_keys.SCOPES))
    if bad:
        raise HTTPException(422, f"Unknown scope(s): {', '.join(bad)}")
    key, prefix, digest = agent_keys.new_key()
    row = ApiKey(
        name=body.name, key_prefix=prefix, key_hash=digest, scopes=sorted(set(body.scopes))
    )
    session.add(row)
    await session.flush()
    audit(session, user, "api_key.create", "api_key", row.id, {"name": row.name})
    await session.commit()
    await session.refresh(row)
    return KeyCreated(**_out(row).model_dump(), key=key)


@router.post("/{key_id}/revoke", response_model=KeyOut)
async def revoke_key(
    key_id: uuid.UUID,
    user: User = Depends(owner_only),
    session: AsyncSession = Depends(get_session),
) -> KeyOut:
    row = await session.get(ApiKey, key_id)
    if row is None:
        raise HTTPException(404, "Key not found")
    row.is_active = False
    audit(session, user, "api_key.revoke", "api_key", row.id, {"name": row.name})
    await session.commit()
    await session.refresh(row)
    return _out(row)
