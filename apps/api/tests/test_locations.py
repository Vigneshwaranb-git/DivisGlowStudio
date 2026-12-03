"""Location landing pages (spec section 10): unique-content guard, owner-only admin, published-only public API."""

import pytest

from app.services import locations as svc

A = "/api/v1/admin/locations"
P = "/api/v1/locations"

NAMAKKAL_BODY = (
    "Families travelling to Namakkal for a wedding often ask how early the artist can arrive and how the morning "
    "is planned around a long drive. We talk through the muhurtham time, the saree and jewellery you will wear, and "
    "the look you want in the photographs. A trial appointment is the best way to settle every detail beforehand, "
    "so on the day itself nobody is rushing. We keep the schedule calm, we bring everything needed to Namakkal, "
    "and the bride has time to sit with her family before the ceremony begins."
)
ERODE_BODY = (
    "Brides from Erode usually plan the whole week together with relatives, so we start with the sequence of "
    "events: mehendi, engagement, muhurtham and reception. Each function gets its own look and its own start "
    "time, and we write the plan down so the family can follow it. For Erode weddings we suggest booking the trial "
    "early, deciding on the hairstyle and flowers at that visit, and confirming the date as soon as the venue is final."
)
INTRO = "Bridal makeup for weddings and receptions, written for brides and families in this town."


def page(slug="namakkal", town="Namakkal", body=NAMAKKAL_BODY, **over):
    return {"slug": slug, "town": town, "intro": INTRO, "body": body, "is_published": True, **over}


# --- the content judge ------------------------------------------------------------------------------


def test_similarity_ignores_the_town_name_so_a_find_and_replace_copy_is_caught():
    copy = NAMAKKAL_BODY.replace("Namakkal", "Erode")
    assert svc.similarity(NAMAKKAL_BODY, "Namakkal", copy, "Erode") >= 0.99
    assert svc.similarity(NAMAKKAL_BODY, "Namakkal", ERODE_BODY, "Erode") < svc.MAX_SIMILARITY


def test_problems_lists_everything_missing():
    p = svc.content_problems(town="Attur", intro="short", body="too short [TBD]", others=[])
    text = " | ".join(p)
    assert (
        "intro" in text
        and "page text" in text
        and "never mentions Attur" in text
        and "placeholder" in text
    )


def test_a_good_page_has_no_problems_and_a_copy_is_rejected():
    assert (
        svc.content_problems(
            town="Namakkal", intro=INTRO, body=NAMAKKAL_BODY, others=[("Erode", ERODE_BODY)]
        )
        == []
    )
    copy = NAMAKKAL_BODY.replace("Namakkal", "Mettur")
    problems = svc.content_problems(
        town="Mettur", intro=INTRO, body=copy, others=[("Namakkal", NAMAKKAL_BODY)]
    )
    assert any("Too similar to the Namakkal page" in p for p in problems)


def test_faq_lines_parse_and_report_the_bad_line():
    assert svc.parse_faqs("Do you travel? | Yes, ask us.\n\nHow long? | About two hours") == [
        {"q": "Do you travel?", "a": "Yes, ask us."},
        {"q": "How long?", "a": "About two hours"},
    ]
    assert svc.faqs_to_text(svc.parse_faqs("A? | B")) == "A? | B"
    with pytest.raises(ValueError, match="FAQ line 2"):
        svc.parse_faqs("A? | B\nno separator here")
    with pytest.raises(ValueError, match="At most"):
        svc.parse_faqs("\n".join(f"q{i} | a" for i in range(svc.MAX_FAQS + 1)))


# --- admin ------------------------------------------------------------------------------------------------


async def test_only_the_owner_can_manage_locations(db, client, login_as):
    assert (await client.get(A)).status_code == 401
    await login_as("staff")
    assert (await client.get(A)).status_code == 403
    assert (await client.post(A, json=page())).status_code == 403


async def test_drafts_can_be_saved_unfinished_but_publishing_is_guarded(
    db, client, login_as, spy_locations
):
    await login_as("owner")
    draft = await client.post(A, json={"slug": "attur", "town": "Attur", "is_published": False})
    assert draft.status_code == 201
    out = draft.json()
    assert out["is_published"] is False and out["problems"]  # tells the owner what is still missing
    r = await client.put(
        f"{A}/{out['id']}", json={**page("attur", "Attur", "tiny"), "is_published": True}
    )
    assert r.status_code == 422 and r.json()["detail"]["code"] == "not_publishable"
    assert "Can't publish yet" in r.json()["detail"]["message"]
    assert (await client.get(f"{P}/attur")).status_code == 404  # nothing leaked


async def test_publish_then_reject_a_copy_and_accept_a_distinct_page(
    db, client, login_as, spy_locations
):
    await login_as("owner")
    ok = await client.post(
        A, json=page("namakkal", "Namakkal", NAMAKKAL_BODY, faqs_text="Do you travel? | Yes.")
    )
    assert (
        ok.status_code == 201
        and ok.json()["problems"] == []
        and ok.json()["faqs"] == [{"q": "Do you travel?", "a": "Yes."}]
    )
    copy = await client.post(
        A, json=page("mettur", "Mettur", NAMAKKAL_BODY.replace("Namakkal", "Mettur"))
    )
    assert (
        copy.status_code == 422
        and "Too similar to the Namakkal page" in copy.json()["detail"]["message"]
    )
    distinct = await client.post(A, json=page("erode", "Erode", ERODE_BODY))
    assert distinct.status_code == 201
    assert ("locations",) in spy_locations


async def test_duplicate_slug_is_a_clean_409_and_bad_input_is_422(db, client, login_as):
    await login_as("owner")
    assert (await client.post(A, json=page())).status_code == 201
    assert (await client.post(A, json=page(town="Erode", body=ERODE_BODY))).status_code == 409
    for bad in (
        {"slug": "Bad Slug"},
        {"slug": "a"},
        {"faqs_text": "no separator"},
        {"seo_title": "x" * 61},
    ):
        assert (
            await client.post(A, json={**page("zz-ok", "Zed", ERODE_BODY), **bad})
        ).status_code == 422, bad


async def test_update_unpublish_and_delete(db, client, login_as, spy_locations):
    await login_as("owner")
    created = (await client.post(A, json=page())).json()
    assert (await client.get(f"{P}/namakkal")).status_code == 200
    r = await client.put(f"{A}/{created['id']}", json={**page(), "is_published": False})
    assert r.status_code == 200
    assert (
        await client.get(f"{P}/namakkal")
    ).status_code == 404  # unpublished = gone from the public API
    assert (await client.delete(f"{A}/{created['id']}")).status_code == 204
    assert (await client.delete(f"{A}/{created['id']}")).status_code == 404
    assert spy_locations.count(("locations",)) >= 3


async def test_publishing_a_page_is_compared_with_the_other_published_pages_only(
    db, client, login_as
):
    await login_as("owner")
    a = (
        await client.post(A, json=page("namakkal", "Namakkal", NAMAKKAL_BODY, is_published=False))
    ).json()
    # a similar DRAFT elsewhere does not block publishing, because drafts are not live pages
    ok = await client.post(
        A, json=page("mettur", "Mettur", NAMAKKAL_BODY.replace("Namakkal", "Mettur"))
    )
    assert ok.status_code == 201
    # but now Namakkal is a copy of a published page
    r = await client.put(f"{A}/{a['id']}", json=page("namakkal", "Namakkal", NAMAKKAL_BODY))
    assert r.status_code == 422


# --- public --------------------------------------------------------------------------------------------------


async def test_public_api_returns_only_published_pages_in_order(db, client, login_as):
    await login_as("owner")
    await client.post(A, json=page("erode", "Erode", ERODE_BODY, sort_order=2))
    await client.post(A, json=page("namakkal", "Namakkal", NAMAKKAL_BODY, sort_order=1))
    await client.post(A, json={"slug": "draft-town", "town": "Draft Town"})
    listing = (await client.get(P)).json()
    assert [x["slug"] for x in listing] == ["namakkal", "erode"]
    full = (await client.get(f"{P}/namakkal")).json()
    assert full["town"] == "Namakkal" and full["body"] == NAMAKKAL_BODY and full["faqs"] == []
    assert set(full) == {
        "slug",
        "town",
        "updated_at",
        "headline",
        "intro",
        "body",
        "travel_note",
        "faqs",
        "seo_title",
        "seo_description",
    }
    assert (await client.get(f"{P}/draft-town")).status_code == 404
    assert (await client.get(f"{P}/nope")).status_code == 404


async def test_launch_check_flags_demo_copy_on_published_pages(db, client, login_as):
    from app.db.check_launch import find_demo_locations

    await login_as("owner")
    await client.post(A, json=page("namakkal", "Namakkal", NAMAKKAL_BODY))
    await client.post(A, json=page("erode", "Erode", "[DEMO] " + ERODE_BODY))
    async with db() as s:
        assert await find_demo_locations(s) == ["erode"]
