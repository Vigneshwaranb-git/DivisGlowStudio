"""Pure pricing logic. All money is integer paise; no floats anywhere."""

from dataclasses import dataclass
from datetime import datetime


class CouponError(Exception):
    pass


@dataclass(frozen=True)
class CouponRule:
    kind: str  # 'percent' | 'flat'
    value: int  # percent (1-100) or paise
    valid_from: datetime | None = None
    valid_to: datetime | None = None
    max_uses: int | None = None
    used_count: int = 0
    is_active: bool = True
    service_ids: frozenset[str] | None = None  # None = applies to everything


@dataclass(frozen=True)
class Totals:
    subtotal_paise: int
    discount_paise: int
    travel_fee_paise: int
    total_paise: int
    advance_paise: int


def check_coupon(rule: CouponRule, now: datetime, service_id: str | None) -> None:
    if not rule.is_active:
        raise CouponError("This coupon is not active")
    if rule.valid_from and now < rule.valid_from:
        raise CouponError("This coupon is not valid yet")
    if rule.valid_to and now > rule.valid_to:
        raise CouponError("This coupon has expired")
    if rule.max_uses is not None and rule.used_count >= rule.max_uses:
        raise CouponError("This coupon has been fully used")
    if rule.service_ids is not None and (service_id is None or service_id not in rule.service_ids):
        raise CouponError("This coupon does not apply to the selected service")


def discount_for(rule: CouponRule, subtotal_paise: int) -> int:
    if rule.kind == "percent":
        pct = max(0, min(rule.value, 100))
        return subtotal_paise * pct // 100
    if rule.kind == "flat":
        return max(0, min(rule.value, subtotal_paise))
    raise CouponError("Unknown coupon type")


def advance_for(total_paise: int, advance_percent: int) -> int:
    """Advance rounded up to the next paisa, never above the total."""
    if total_paise <= 0:
        return 0
    pct = max(1, min(advance_percent, 100))
    return min(total_paise, (total_paise * pct + 99) // 100)


def compute_totals(
    base_paise: int,
    addon_paise: list[int],
    advance_percent: int,
    discount_paise: int = 0,
    travel_fee_paise: int = 0,
    full_payment: bool = False,
) -> Totals:
    subtotal = base_paise + sum(addon_paise)
    discount = max(0, min(discount_paise, subtotal))
    total = subtotal - discount + travel_fee_paise
    advance = total if full_payment else advance_for(total, advance_percent)
    return Totals(subtotal, discount, travel_fee_paise, total, advance)
