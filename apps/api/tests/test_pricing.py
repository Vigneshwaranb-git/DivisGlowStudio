from datetime import UTC, datetime, timedelta

import pytest

from app.services.pricing import (
    CouponError,
    CouponRule,
    advance_for,
    check_coupon,
    compute_totals,
    discount_for,
)

NOW = datetime(2026, 12, 1, tzinfo=UTC)


def test_totals_with_addons_and_percent_coupon():
    rule = CouponRule(kind="percent", value=10)
    discount = discount_for(rule, 1_000_000 + 200_000)
    t = compute_totals(1_000_000, [200_000], 30, discount_paise=discount)
    assert t.subtotal_paise == 1_200_000
    assert t.discount_paise == 120_000
    assert t.total_paise == 1_080_000
    assert t.advance_paise == 324_000


def test_flat_coupon_never_exceeds_subtotal():
    assert discount_for(CouponRule(kind="flat", value=5_000_000), 100_000) == 100_000


def test_advance_rounds_up_and_caps():
    assert advance_for(1001, 30) == 301  # 300.3 -> 301
    assert advance_for(100, 100) == 100
    assert advance_for(0, 30) == 0


def test_full_payment_for_classes():
    t = compute_totals(250_000, [], 30, full_payment=True)
    assert t.advance_paise == t.total_paise == 250_000


def test_travel_fee_added_after_discount():
    t = compute_totals(100_000, [], 50, discount_paise=10_000, travel_fee_paise=5_000)
    assert t.total_paise == 95_000


@pytest.mark.parametrize(
    "rule",
    [
        CouponRule(kind="percent", value=10, is_active=False),
        CouponRule(kind="percent", value=10, valid_from=NOW + timedelta(days=1)),
        CouponRule(kind="percent", value=10, valid_to=NOW - timedelta(days=1)),
        CouponRule(kind="percent", value=10, max_uses=5, used_count=5),
        CouponRule(kind="percent", value=10, service_ids=frozenset({"other"})),
    ],
)
def test_invalid_coupons(rule):
    with pytest.raises(CouponError):
        check_coupon(rule, NOW, "svc-1")


def test_valid_coupon_passes():
    check_coupon(CouponRule(kind="flat", value=100, service_ids=frozenset({"svc-1"})), NOW, "svc-1")
