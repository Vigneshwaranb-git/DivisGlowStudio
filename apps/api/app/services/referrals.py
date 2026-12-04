"""Referral codes and gift vouchers, built on coupons (one discount mechanism, one place to audit).

The studio sets the numbers in site settings (key `referral`: {"friend_percent": 10, "reward_paise": 50000}).
Until it does, referrals are OFF: we never invent a discount.
"""

import secrets
from datetime import UTC, datetime, timedelta

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import Booking, Coupon, Customer, SiteSetting

_ALPHABET = "ABCDEFGHJKMNPQRSTUVWXYZ23456789"  # no 0/O/1/I/L: easy to read out on a phone call
REWARD_DAYS = 180
VOUCHER_DAYS = 365


def random_code(prefix: str, n: int = 6) -> str:
    return f"{prefix}-" + "".join(secrets.choice(_ALPHABET) for _ in range(n))


async def config(session: AsyncSession) -> dict[str, int] | None:
    row = await session.get(SiteSetting, "referral")
    v = row.value if row is not None else None
    if not isinstance(v, dict):
        return None
    pct, reward = v.get("friend_percent"), v.get("reward_paise")
    if isinstance(pct, int) and isinstance(reward, int) and 1 <= pct <= 90 and reward > 0:
        return {"friend_percent": pct, "reward_paise": reward}
    return None


async def has_completed_booking(session: AsyncSession, customer: Customer) -> bool:
    found = await session.scalar(
        select(Booking.id)
        .where(Booking.customer_id == customer.id, Booking.status.in_(("confirmed", "completed")))
        .limit(1)
    )
    return found is not None


async def code_for(session: AsyncSession, customer: Customer, cfg: dict[str, int]) -> Coupon:
    """The customer's own share code (created once)."""
    existing = await session.scalar(
        select(Coupon).where(
            Coupon.category == "referral", Coupon.referrer_customer_id == customer.id
        )
    )
    if existing is not None:
        return existing
    coupon = Coupon(
        code=random_code("REF"),
        kind="percent",
        value=cfg["friend_percent"],
        category="referral",
        referrer_customer_id=customer.id,
        note=f"Referral code of {customer.name}",
    )
    session.add(coupon)
    await session.flush()
    return coupon


async def grant_reward(session: AsyncSession, booking: Booking) -> None:
    """When a referred friend's booking is confirmed, give the referrer a one-time thank-you coupon. Idempotent."""
    if booking.coupon_id is None:
        return
    used = await session.get(Coupon, booking.coupon_id)
    if used is None or used.category != "referral" or used.referrer_customer_id is None:
        return
    cfg = await config(session)
    if cfg is None or used.referrer_customer_id == booking.customer_id:
        return
    code = f"THX-{booking.ref_code}"
    if await session.scalar(select(Coupon.id).where(Coupon.code == code)) is not None:
        return
    friend = await session.get(Customer, booking.customer_id)
    session.add(
        Coupon(
            code=code,
            kind="flat",
            value=cfg["reward_paise"],
            max_uses=1,
            valid_to=datetime.now(UTC) + timedelta(days=REWARD_DAYS),
            category="reward",
            referrer_customer_id=used.referrer_customer_id,
            note=f"Thank-you: {friend.name if friend else 'a friend'} booked with your code",
        )
    )
