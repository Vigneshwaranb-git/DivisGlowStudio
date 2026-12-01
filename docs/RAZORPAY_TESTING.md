# Testing Razorpay locally (TEST MODE only)

Never put live keys (`rzp_live_*`) on a dev machine. The API refuses them outside `ENVIRONMENT=production`.

## 1. Configure `.env` (repo root, never committed)
```
RAZORPAY_KEY_ID=rzp_test_...
RAZORPAY_KEY_SECRET=...
RAZORPAY_WEBHOOK_SECRET=...      # you choose this; the same value goes in the dashboard in step 4
NEXT_PUBLIC_RAZORPAY_KEY_ID=rzp_test_...
```

## 2. Start the stack
```
docker compose -f infra/docker-compose.yml up -d --build db redis api
docker compose -f infra/docker-compose.yml run --rm api alembic upgrade head
docker compose -f infra/docker-compose.yml run --rm api python -m app.db.seed_demo   # fake [DEMO] services
npm run dev:web                                                                      # http://localhost:3000
```

## 3. Open a tunnel to the API (ngrok)
```
ngrok http 8000
```
Copy the `https://<name>.ngrok-free.app` URL. Webhook URL = `<that URL>/api/v1/webhooks/razorpay`.
(The URL changes each time you restart the free ngrok tunnel; update the dashboard when it does.)

## 4. Register the webhook (Razorpay dashboard, **Test Mode** toggle on)
Settings > Webhooks > Add new webhook:
- URL: the webhook URL above
- Secret: exactly the `RAZORPAY_WEBHOOK_SECRET` from `.env`
- Events: `payment.captured` and `payment.failed`

## 5. One-command smoke test (real test-mode order + signed webhook through the tunnel)
```
docker compose -f infra/docker-compose.yml run --rm api \
  python -m app.tools.razorpay_smoke --base-url https://<name>.ngrok-free.app
```
It checks the keys are test keys, creates a real Razorpay test order, proves a forged signature is rejected,
that a signed event confirms the booking, and that a duplicate delivery changes nothing.

## 6. Pay once by hand (what customers do)
Open http://localhost:3000/book, pick **[DEMO] Bridal Trial (instant)**, a date, fill the form, accept the policies and
pay. In Razorpay Checkout use the test credentials:
- Card `4111 1111 1111 1111`, any future expiry, any CVV, any name (OTP page: choose Success)
- UPI `success@razorpay` (success) or `failure@razorpay` (failure)

Expected: you land on `/booking/<ref>`, it says "Waiting for payment" for a few seconds, then "You're booked!" once
Razorpay's webhook reaches the API through the tunnel. In the ngrok window (http://127.0.0.1:4040) you can see the
`POST /api/v1/webhooks/razorpay` request and replay it. To test failure: pay with `failure@razorpay`; the hold is
released immediately and the date reopens for other customers.

## Troubleshooting
- 400 on the webhook: the dashboard secret differs from `RAZORPAY_WEBHOOK_SECRET`, or the body was altered by a proxy.
- Booking stays "Waiting for payment": the webhook is not arriving (tunnel down, wrong URL, events not ticked).
- "Payments are not available right now" (503): keys missing, or a non-test key outside production.
