"""What counts as "taking up" a date, slot or class seat. Single source of truth.

A booking occupies capacity when it is awaiting approval or confirmed, or when it is `held` /
`awaiting_payment` and its hold has not expired yet. Cancelled, completed, no-show and expired
holds do not occupy anything.
"""

import uuid

from sqlalchemy import and_, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.sql.elements import ColumnElement

from app.db.models import Booking

# Always occupy until a human or the webhook changes them.
OCCUPYING_STATUSES = ("pending_approval", "confirmed")


def occupying() -> ColumnElement[bool]:
    return or_(
        Booking.status.in_(OCCUPYING_STATUSES),
        # held (10 min, customer paying) and awaiting_payment (admin-approved, time-limited) occupy
        # only while their hold is live. awaiting_payment with no hold set is treated as live.
        and_(Booking.status == "held", Booking.hold_expires_at > func.now()),
        and_(
            Booking.status == "awaiting_payment",
            or_(Booking.hold_expires_at.is_(None), Booking.hold_expires_at > func.now()),
        ),
    )


async def count_batch_seats(
    session: AsyncSession, batch_ids: list[uuid.UUID]
) -> dict[uuid.UUID, int]:
    """Seats taken per class batch (one query)."""
    if not batch_ids:
        return {}
    rows = await session.execute(
        select(Booking.class_batch_id, func.count())
        .where(Booking.class_batch_id.in_(batch_ids), occupying())
        .group_by(Booking.class_batch_id)
    )
    return {bid: int(n) for bid, n in rows if bid is not None}
