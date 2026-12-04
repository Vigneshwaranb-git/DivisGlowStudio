"""The Razorpay smoke tool must itself be trustworthy: run it against the in-process app with Razorpay faked."""

import httpx
import pytest

from app.db.models import Service, ServiceCategory
from app.main import app
from app.services import payments
from app.tools import razorpay_smoke as smoke


async def test_smoke_tool_passes_end_to_end_against_the_app(db, monkeypatch, capsys):
    async with db() as s:
        cat = ServiceCategory(name="Bridal", slug="bridal")
        s.add(cat)
        await s.flush()
        s.add(Service(category_id=cat.id, name="[DEMO] Trial", slug="demo-trial", base_price_paise=50_000,
                      booking_mode="instant", booking_unit="day", advance_percent=30, max_per_day=5))
        await s.commit()

    async def fake_order(amount_paise, receipt, **kw):
        return {"id": "order_SMOKE123", "amount": amount_paise}

    monkeypatch.setattr(payments, "create_razorpay_order", fake_order)
    real = httpx.AsyncClient
    monkeypatch.setattr(smoke.httpx, "AsyncClient", lambda **kw: real(**{"transport": httpx.ASGITransport(app=app), **kw}))

    await smoke.main("http://test")
    out = capsys.readouterr().out
    assert "FAIL" not in out and "All checks passed" in out
    assert "rzp_test_key" not in out and "test_key_secret" not in out and "whsec_test_secret" not in out  # no secrets printed


async def test_smoke_tool_refuses_live_keys(monkeypatch):
    monkeypatch.setenv("RAZORPAY_KEY_ID", "rzp_live_ABC")
    from app.core.config import get_settings

    get_settings.cache_clear()
    with pytest.raises(SystemExit):
        await smoke.main("http://test")
