"""End-to-end smoke test for booking + Razorpay TEST MODE (local API or an ngrok tunnel).

    docker compose -f infra/docker-compose.yml run --rm api \\
        python -m app.tools.razorpay_smoke --base-url https://<your-subdomain>.ngrok-free.app

What it does (never prints secrets):
  1. checks the keys are Razorpay TEST keys (rzp_test_*),
  2. books a free date on the first instant-mode demo service
     (run `python -m app.db.seed_demo` first),
  3. creates a REAL Razorpay test-mode order through our API,
  4. delivers a payment.captured webhook, signed with RAZORPAY_WEBHOOK_SECRET, to
     <base-url>/api/v1/webhooks/razorpay
     (so it proves tunnel -> API -> signature check -> booking confirmed),
  5. re-sends the same event to prove idempotency, and checks the booking is confirmed exactly once.

It does NOT complete a card payment: do that once by hand in the browser with Razorpay's test card
(see docs/RAZORPAY_TESTING.md). Exit code 0 = all checks passed.
"""

import argparse
import asyncio
import hashlib
import hmac
import json
import sys
from datetime import date

import httpx

from app.core.config import get_settings

PHONE = "9876543210"  # synthetic test customer


def sign(body: bytes, secret: str) -> str:
    return hmac.new(secret.encode(), body, hashlib.sha256).hexdigest()


def check(ok: bool, label: str) -> None:
    print(f"  [{'ok' if ok else 'FAIL'}] {label}")
    if not ok:
        sys.exit(1)


async def main(base_url: str) -> None:
    s = get_settings()
    api = base_url.rstrip("/") + "/api/v1"
    print(f"Smoke test against {base_url}")
    check(s.razorpay_key_id.startswith("rzp_test_"), "Razorpay key is a TEST key (rzp_test_*)")
    check(
        bool(s.razorpay_key_secret and s.razorpay_webhook_secret),
        "key secret and webhook secret are configured",
    )

    async with httpx.AsyncClient(timeout=20, follow_redirects=False) as c:
        r = await c.get(f"{base_url.rstrip('/')}/health")
        check(r.status_code == 200, "API reachable at that URL (/health)")

        services = (await c.get(f"{api}/services")).json()
        svc = next(
            (
                x
                for x in services
                if x["booking_mode"] == "instant"
                and x["base_price_paise"]
                and x["booking_unit"] == "day"
            ),
            None,
        )
        check(
            svc is not None,
            "an instant-mode, priced, day-based service exists (run app.db.seed_demo)",
        )
        assert svc is not None  # check() exits otherwise; narrows the type for mypy

        month = date.today().strftime("%Y-%m")
        days: dict[str, str] = {}
        for _ in range(3):  # this month, then following months
            days = (
                await c.get(f"{api}/availability", params={"service_id": svc["id"], "month": month})
            ).json()["days"]
            free = sorted(d for d, st in days.items() if st in ("available", "limited"))
            if free:
                break
            y, m = int(month[:4]), int(month[5:])
            month = f"{y + (m == 12)}-{(m % 12) + 1:02d}"
        check(bool(free), "a free date was found")

        booking = await c.post(
            f"{api}/bookings",
            json={
                "booking_type": "service",
                "service_id": svc["id"],
                "event_date": free[0],
                "addon_ids": [],
                "customer": {"name": "Smoke Test", "phone": PHONE, "whatsapp_opt_in": False},
                "accept_policies": True,
                "source": "smoke-test",
            },
        )
        check(booking.status_code == 201, f"booking created and held ({booking.status_code})")
        b = booking.json()
        check(
            b["status"] == "held" and b["advance_paise"] > 0,
            "booking is held with a payable advance",
        )

        order_resp = await c.post(
            f"{api}/bookings/{b['ref_code']}/payment-order", params={"phone": PHONE}
        )
        check(order_resp.status_code == 200, f"payment order created ({order_resp.status_code})")
        order = order_resp.json()
        check(order["order_id"].startswith("order_"), "order id came from Razorpay (order_...)")
        check(order["key_id"].startswith("rzp_test_"), "checkout key is a test key")

        event = json.dumps(
            {
                "event": "payment.captured",
                "payload": {
                    "payment": {
                        "entity": {
                            "id": "pay_SMOKETEST",
                            "order_id": order["order_id"],
                            "amount": order["amount_paise"],
                            "method": "upi",
                        }
                    }
                },
            }
        ).encode()
        headers = {"X-Razorpay-Signature": sign(event, s.razorpay_webhook_secret)}
        hook = f"{api}/webhooks/razorpay"

        bad = await c.post(hook, content=event, headers={"X-Razorpay-Signature": "0" * 64})
        check(bad.status_code == 400, "a forged signature is rejected (400)")
        good = await c.post(hook, content=event, headers=headers)
        check(
            good.status_code == 200 and good.json() == {"status": "confirmed"},
            f"signed webhook confirms the booking ({good.text.strip()})",
        )
        again = await c.post(hook, content=event, headers=headers)
        check(again.json() == {"status": "duplicate"}, "a duplicate delivery is a no-op")

        final = (await c.get(f"{api}/bookings/{b['ref_code']}", params={"phone": PHONE})).json()
        check(
            final["status"] == "confirmed" and final["paid_paise"] == order["amount_paise"],
            "booking confirmed, advance counted exactly once",
        )

    print(f"\nAll checks passed. Booking {b['ref_code']} confirmed (synthetic payment).")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--base-url", default="http://localhost:8000")
    asyncio.run(main(ap.parse_args().base_url))
