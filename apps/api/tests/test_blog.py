"""Blog (English + Tamil): publish guard, language check, translation links, published-only public API."""

import pytest

from app.services import blog as svc

A = "/api/v1/admin/blog"
P = "/api/v1/blog"

EN_BODY = (
    "A bridal trial is the best way to settle every detail before the wedding. We talk about the saree and "
    "jewellery you will wear, the hairstyle you want, and how the morning will run on the day itself. "
    "Bring photographs of looks you like, and tell us about any skin sensitivities, so we can plan products "
    "that suit you and last through a long ceremony. Most brides book the trial a few weeks before the date."
)
TA_BODY = (
    "திருமணத்திற்கு முன் ஒப்பனை சோதனை செய்வது மிகவும் முக்கியம். நீங்கள் அணியும் புடவை, நகைகள் மற்றும் "
    "சிகை அலங்காரம் பற்றி முன்கூட்டியே பேசி முடிவு செய்யலாம். உங்களுக்குப் பிடித்த தோற்றங்களின் "
    "புகைப்படங்களைக் கொண்டு வாருங்கள், தோல் உணர்திறன் இருந்தால் எங்களிடம் சொல்லுங்கள். பெரும்பாலான "
    "மணப்பெண்கள் திருமண தேதிக்கு சில வாரங்களுக்கு முன்பே இந்த சோதனையை முன்பதிவு செய்கிறார்கள். "
    "இதனால் திருமண நாளில் எந்த அவசரமும் இல்லாமல் அமைதியாக ஒப்பனை செய்ய முடியும்."
)


def post(slug="bridal-trial-guide", lang="en", body=EN_BODY, **over):
    title = "How to prepare for a bridal trial" if lang == "en" else "திருமண ஒப்பனை சோதனை வழிகாட்டி"
    excerpt = (
        "What to bring and what to decide before your bridal makeup trial."
        if lang == "en"
        else "திருமண ஒப்பனை சோதனைக்கு முன் என்ன கொண்டு வர வேண்டும் என்பதற்கான வழிகாட்டி."
    )
    return {
        "slug": slug,
        "lang": lang,
        "title": title,
        "excerpt": excerpt,
        "body": body,
        "is_published": True,
        **over,
    }


def test_language_judge():
    assert svc.tamil_share(TA_BODY) > 0.9 and svc.tamil_share(EN_BODY) == 0
    ok = svc.content_problems(
        lang="en",
        title="A long enough title",
        excerpt="A plain summary sentence that is long enough.",
        body=EN_BODY,
    )
    assert ok == []
    wrong = svc.content_problems(
        lang="ta",
        title="A long enough title",
        excerpt="A plain summary sentence that is long enough.",
        body=EN_BODY,
    )
    assert any("Tamil script" in p for p in wrong)
    wrong2 = svc.content_problems(
        lang="en", title="திருமண ஒப்பனை வழிகாட்டி", excerpt="ப" * 50, body=TA_BODY
    )
    assert any("marked English" in p for p in wrong2)
    short = svc.content_problems(lang="en", title="Hi", excerpt="tiny", body="too short [TBD]")
    assert len(short) >= 4


async def test_only_the_owner_manages_the_blog(db, client, login_as):
    assert (await client.get(A)).status_code == 401
    await login_as("staff")
    assert (await client.get(A)).status_code == 403
    assert (await client.post(A, json=post())).status_code == 403


async def test_drafts_save_unfinished_but_publishing_is_guarded(db, client, login_as):
    await login_as("owner")
    d = await client.post(
        A, json={"slug": "draft-one", "title": "Draft one", "is_published": False}
    )
    assert d.status_code == 201 and d.json()["problems"] and d.json()["published_at"] is None
    r = await client.put(f"{A}/{d.json()['id']}", json=post("draft-one", body="tiny"))
    assert r.status_code == 422 and r.json()["detail"]["code"] == "not_publishable"
    assert (await client.get(f"{P}/draft-one")).status_code == 404
    assert (await client.get(P)).json() == []


async def test_publish_english_and_tamil_with_translation_links(db, client, login_as):
    await login_as("owner")
    en = await client.post(A, json=post())
    assert en.status_code == 201 and en.json()["problems"] == [] and en.json()["published_at"]
    ta = await client.post(
        A, json=post("bridal-trial-ta", "ta", TA_BODY, translation_slug="bridal-trial-guide")
    )
    assert ta.status_code == 201
    # link the English post back
    r = await client.put(f"{A}/{en.json()['id']}", json=post(translation_slug="bridal-trial-ta"))
    assert r.status_code == 200

    pub = (await client.get(f"{P}/bridal-trial-guide")).json()
    assert pub["translation"] == {"slug": "bridal-trial-ta", "lang": "ta"}
    assert pub["reading_minutes"] >= 1 and pub["cover"] is None
    assert [p["slug"] for p in (await client.get(P, params={"lang": "ta"})).json()] == [
        "bridal-trial-ta"
    ]
    assert len((await client.get(P)).json()) == 2


async def test_translation_rules_and_language_mismatch(db, client, login_as):
    await login_as("owner")
    assert (await client.post(A, json=post())).status_code == 201
    same = await client.post(A, json=post("another-en", translation_slug="bridal-trial-guide"))
    assert same.status_code == 422 and "other language" in same.json()["detail"]
    missing = await client.post(A, json=post("zz-ta", "ta", TA_BODY, translation_slug="nope-nope"))
    assert missing.status_code == 422
    wrong = await client.post(A, json=post("ta-but-english", "ta", EN_BODY))
    assert wrong.status_code == 422 and "Tamil script" in wrong.json()["detail"]["message"]


async def test_unpublished_translation_is_not_linked_and_slug_conflict(db, client, login_as):
    await login_as("owner")
    await client.post(A, json=post())
    await client.post(
        A,
        json=post(
            "bridal-trial-ta",
            "ta",
            TA_BODY,
            translation_slug="bridal-trial-guide",
            is_published=False,
        ),
    )
    en = (await client.get(A)).json()
    en_id = next(p["id"] for p in en if p["slug"] == "bridal-trial-guide")
    await client.put(f"{A}/{en_id}", json=post(translation_slug="bridal-trial-ta"))
    assert (await client.get(f"{P}/bridal-trial-guide")).json()["translation"] is None
    assert (await client.post(A, json=post())).status_code == 409
    assert (await client.post(A, json=post("Bad Slug"))).status_code == 422


@pytest.mark.parametrize("n", [1])
async def test_delete(db, client, login_as, n):
    await login_as("owner")
    created = await client.post(A, json=post())
    assert (await client.delete(f"{A}/{created.json()['id']}")).status_code == 204
    assert (await client.get(f"{P}/bridal-trial-guide")).status_code == 404
