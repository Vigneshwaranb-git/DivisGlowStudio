"""Tamil text for services, classes and FAQs: staff edit, public map, fall back to English when empty."""

from app.db.models import Faq
from tests.booking_helpers import make_service

A = "/api/v1/admin/translations"
P = "/api/v1/translations/ta"


async def test_requires_login(db, client):
    assert (await client.get(f"{A}/service")).status_code == 401
    assert (await client.get(P)).status_code == 200  # public, and empty
    assert (await client.get(P)).json() == {"service": {}, "class": {}, "faq": {}}


async def test_staff_saves_tamil_text_and_the_public_map_serves_only_filled_fields(db, client, login_as):
    svc = await make_service(db)
    async with db() as s:
        faq = Faq(group_name="Bridal", question="Do you travel?", answer_md="Yes.", is_published=True)
        s.add(faq)
        await s.commit()
    await login_as("staff")
    rows = (await client.get(f"{A}/service")).json()
    assert rows[0]["english"]["name"] == "[DEMO] Bridal" and rows[0]["tamil"] == {"name": "", "short_desc": ""}

    r = await client.put(f"{A}/service/{svc.id}", json={"fields": {"name": "  மணப்பெண் ஒப்பனை  ", "short_desc": ""}})
    assert r.status_code == 200 and r.json()["tamil"]["name"] == "மணப்பெண் ஒப்பனை"
    await client.put(f"{A}/faq/{faq.id}", json={"fields": {"question": "நீங்கள் பயணம் செய்வீர்களா?", "answer_md": "ஆம்."}})

    pub = (await client.get(P)).json()
    assert pub["service"][str(svc.id)] == {"name": "மணப்பெண் ஒப்பனை"}  # empty short_desc left out
    assert pub["faq"][str(faq.id)]["question"].startswith("நீங்கள்")

    again = await client.put(f"{A}/service/{svc.id}", json={"fields": {"name": "புதிய பெயர்"}})  # update, not duplicate
    assert again.status_code == 200
    assert (await client.get(P)).json()["service"][str(svc.id)] == {"name": "புதிய பெயர்"}


async def test_rejects_unknown_fields_and_missing_items(db, client, login_as):
    svc = await make_service(db)
    await login_as("staff")
    bad = await client.put(f"{A}/service/{svc.id}", json={"fields": {"price": "1"}})
    assert bad.status_code == 422
    import uuid

    assert (await client.put(f"{A}/service/{uuid.uuid4()}", json={"fields": {"name": "x"}})).status_code == 404
    assert (await client.get(f"{A}/nonsense")).status_code == 422
