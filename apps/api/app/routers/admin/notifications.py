"""Notification log: see what was sent (or why not), retry failures, run the dispatcher by hand."""

import uuid
from datetime import datetime
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import Notification, User
from app.db.session import get_session
from app.routers.deps import current_user
from app.services.notify import core

router = APIRouter(prefix="/admin/notifications", tags=["admin-notifications"])


class NotificationOut(BaseModel):
    id: uuid.UUID
    channel: str
    template: str
    to_address: str
    status: str
    attempts: int
    provider: str | None
    error: str | None
    sent_at: datetime | None
    next_attempt_at: datetime | None
    created_at: datetime
    preview: str | None


def _out(n: Notification) -> NotificationOut:
    return NotificationOut(
        id=n.id,
        channel=n.channel,
        template=n.template,
        to_address=n.to_address,
        status=n.status,
        attempts=n.attempts,
        provider=n.provider,
        error=n.error,
        sent_at=n.sent_at,
        next_attempt_at=n.next_attempt_at,
        created_at=n.created_at,
        preview=((n.payload or {}).get("rendered")),
    )


@router.get("", response_model=list[NotificationOut])
async def list_notifications(
    status: Literal["queued", "sending", "retry", "sent", "failed", "skipped"] | None = None,
    limit: int = Query(default=100, ge=1, le=500),
    _: User = Depends(current_user),
    session: AsyncSession = Depends(get_session),
):
    q = select(Notification).order_by(Notification.created_at.desc()).limit(limit)
    if status:
        q = q.where(Notification.status == status)
    return [_out(n) for n in await session.scalars(q)]


@router.get("/summary")
async def summary(
    _: User = Depends(current_user), session: AsyncSession = Depends(get_session)
) -> dict[str, int]:
    rows = await session.execute(
        select(Notification.status, func.count()).group_by(Notification.status)
    )
    return {s: int(n) for s, n in rows}


@router.post("/{notification_id}/retry", status_code=202)
async def retry(
    notification_id: uuid.UUID,
    _: User = Depends(current_user),
    session: AsyncSession = Depends(get_session),
) -> dict[str, str]:
    if not await core.retry_failed(session, notification_id):
        raise HTTPException(409, "Only failed notifications can be retried")
    return {"status": "queued"}


@router.post("/dispatch")
async def dispatch_now(
    _: User = Depends(current_user), session: AsyncSession = Depends(get_session)
) -> dict[str, int]:
    """Send everything that is due right now (the worker does this every minute)."""
    stats = await core.dispatch_due(session)
    return {"sent": stats.sent, "retried": stats.retried, "failed": stats.failed}
