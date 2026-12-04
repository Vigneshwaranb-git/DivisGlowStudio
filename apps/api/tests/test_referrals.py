"""Gift vouchers and referral codes (built on coupons)."""

from sqlalchemy import select

from app.db.models import Booking, Coupon, Customer, SiteSetting
from app.services import referrals
from tests.booking_helpers import make_service, open_slots, service_payload

V = "/api/v1/admin/vouchers"
R = "/api/v1/referrals/code"
B = "/api/v1/bookings"


async def turn_on(db, pct=10, reward=50_000):
    async with db() as s:
        s.add(SiteSetting(key="referral", value={"friend_percent": pct, "reward_paise": reward}))
        await s.commit()


async def confirmed_customer(db, svc, i=0) -> Customer:
    async with db() as s:
        c = Customer(name=f"Referrer {i}", phone=f"98765432{i:02d}", email=f"ref{i}@example.com", whatsapp_opt_in=True)
        s.add(c)
        await s.flush()
        s.add(
            Booking(
                ref_code=f"DGS-REF{i}",
                customer_id=c.id,
                booking_type="service",
                service_id=svc.id,
                status="confirmed",
                subtotal_paise=1,
                total_paise=1,
                advance_paise=1,
            )
        )
        await s.commit()
        return c


def test_codes_are_unambiguous():
    code = referrals.random_code("REF")
    assert code.startswith("REF-") and len(code) == 10 and not set("01OIL") & set(code[4:])


async def test_owner_creates_a_gift_voucher_that_works_once(db, client, login_as):
    svc = await make_service(db, max_per_day=5)
    await open_slots(db)
    await login_as("owner")
    r = await client.post(V, json={"amount_paise": 200_000, "recipient_name": "Asha"})
    assert r.status_code == 201 and r.json()["code"].startswith("GIFT-") and r.json()["amount_paise"] == 200_000
    code = r.json()["code"]
    shown = [c for c in (await client.get("/api/v1/admin/coupons")).json() if c["code"] == code][0]
    assert shown["category"] == "voucher" and "Asha" in shown["note"]

    ok = await client.post(B, json=service_payload(svc.id, 1, coupon_code=code))
    assert ok.status_code == 201 and ok.json()["discount_paise"] == 200_000
    again = await client.post(B, json=service_payload(svc.id, 2, coupon_code=code))
    assert again.status_code == 422  # one use only


async def test_only_the_owner_issues_vouchers(db, client, login_as):
    assert (await client.post(V, json={"amount_paise": 1000})).status_code == 401
    await login_as("staff")
    assert (await client.post(V, json={"amount_paise": 1000})).status_code == 403


async def sent_codes(db):
    from app.db.models import Notification

    async with db() as s:
        return list(
            await s.scalars(select(Notification).where(Notification.template == "referral_code"))
        )


async def test_referrals_are_off_until_the_studio_sets_the_numbers(db, client):
    svc = await make_service(db)
    await confirmed_customer(db, svc)
    r = await client.post(R, json={"phone": "9876543200"})
    assert r.status_code == 202 and await sent_codes(db) == []


async def test_the_code_is_sent_never_shown_and_the_answer_never_reveals_who_booked(db, client):
    svc = await make_service(db)
    await turn_on(db)
    await confirmed_customer(db, svc)
    known = await client.post(R, json={"phone": "9876543200"})
    unknown = await client.post(R, json={"phone": "9000000000"})
    assert known.status_code == unknown.status_code == 202
    assert known.json() == unknown.json()  # identical answer: nothing leaks
    assert "REF-" not in known.text
    assert (await client.post(R, json={"phone": "123"})).status_code == 422

    rows = await sent_codes(db)
    assert rows and all("REF-" in str(r.payload) for r in rows)  # queued for the customer's own number
    again = await client.post(R, json={"phone": "9876543200"})  # same day: no second message
    assert again.status_code == 202 and len(await sent_codes(db)) == len(rows)


async def test_friend_gets_the_discount_referrer_gets_a_reward_once_confirmed(db, client, login_as):
    svc = await make_service(db, max_per_day=5)
    await open_slots(db)
    await turn_on(db, pct=10, reward=50_000)
    await confirmed_customer(db, svc)
    await client.post(R, json={"phone": "9876543200"})
    async with db() as s:
        code = (await s.scalars(select(Coupon).where(Coupon.category == "referral"))).one().code

    own = await client.post(B, json=service_payload(svc.id, 0, coupon_code=code))  # the referrer's own phone
    assert own.status_code == 422 and "own referral" in str(own.json())

    friend = await client.post(B, json=service_payload(svc.id, 5, coupon_code=code))
    assert friend.status_code == 201 and friend.json()["discount_paise"] == 100_000  # 10% of 10,00,000
    ref = friend.json()["ref_code"]

    async with db() as s:  # payment confirmed -> reward (called by the webhook path)
        b = (await s.scalars(select(Booking).where(Booking.ref_code == ref))).one()
        await referrals.grant_reward(s, b)
        await referrals.grant_reward(s, b)  # idempotent
        await s.commit()
        rewards = list(await s.scalars(select(Coupon).where(Coupon.category == "reward")))
        assert len(rewards) == 1 and rewards[0].value == 50_000 and rewards[0].code == f"THX-{ref}"
        assert rewards[0].max_uses == 1 and rewards[0].referrer_customer_id is not None
