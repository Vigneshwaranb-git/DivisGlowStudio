import uuid
from datetime import date, timedelta

import pytest

from app.db.session import get_session
from app.main import app
from app.schemas.enquiry import normalize_phone


class FakeSession:
    def __init__(self):
        self.added = []

    def add(self, obj):
        obj.id = uuid.uuid4()
        self.added.append(obj)

    async def commit(self):
        pass

    async def flush(self):
        pass

    async def get(self, *args, **kwargs):  # site settings lookup for the owner contacts
        return None

    async def execute(self, *args, **kwargs):  # outbox insert (notifications)
        from types import SimpleNamespace

        return SimpleNamespace(rowcount=1)


@pytest.fixture
def fake_session():
    fake = FakeSession()

    async def override():
        yield fake

    app.dependency_overrides[get_session] = override
    yield fake
    app.dependency_overrides.clear()


VALID = {"name": "Asha", "phone": "+91 98765 43210", "message": "Bridal trial please"}


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("+91 98765-43210", "9876543210"),
        ("09876543210", "9876543210"),
        ("9876543210", "9876543210"),
    ],
)
def test_phone_normalised(raw, expected):
    assert normalize_phone(raw) == expected


@pytest.mark.parametrize("raw", ["12345", "5876543210", "abcdefghij", ""])
def test_phone_rejected(raw):
    with pytest.raises(ValueError):
        normalize_phone(raw)


async def test_creates_enquiry(client, fake_session):
    r = await client.post("/api/v1/enquiries", json=VALID)
    assert r.status_code == 201
    assert len(fake_session.added) == 1
    assert fake_session.added[0].phone == "9876543210"
    assert fake_session.added[0].status == "new"


async def test_honeypot_stores_nothing(client, fake_session):
    r = await client.post("/api/v1/enquiries", json={**VALID, "website": "http://spam"})
    assert r.status_code == 201
    assert fake_session.added == []


async def test_rejects_bad_input(client, fake_session):
    yesterday = (date.today() - timedelta(days=1)).isoformat()
    for bad in (
        {**VALID, "phone": "123"},
        {**VALID, "name": "A"},
        {**VALID, "email": "nope"},
        {**VALID, "event_date": yesterday},
        {**VALID, "message": "x" * 2001},
    ):
        r = await client.post("/api/v1/enquiries", json=bad)
        assert r.status_code == 422, bad
    assert fake_session.added == []
