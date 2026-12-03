"""Phase 9 launch hardening: two-factor sign-in (TOTP), enquiry -> booking, gallery bulk add and reorder."""

import base64

import pytest
from sqlalchemy import select

from app.core import crypto, totp
from app.core.security import create_token, hash_password
from app.db.models import Booking, Enquiry, GalleryItem, User
from tests.booking_helpers import make_batch, make_service
from tests.test_admin_content import media

AUTH = "/api/v1/admin/auth"
PASSWORD = "correct-horse-battery-staple"


# --- TOTP primitives -----------------------------------------------------------------------------------

RFC_SECRET = base64.b32encode(b"12345678901234567890").decode().rstrip("=")


@pytest.mark.parametrize(
    ("t", "code"),
    [
        (59, "287082"),
        (1111111109, "081804"),
        (1111111111, "050471"),
        (1234567890, "005924"),
        (2000000000, "279037"),
    ],
)
def test_matches_the_rfc_6238_test_vectors(t, code):
    assert totp.code_at(RFC_SECRET, totp.current_step(t)) == code


def test_verify_tolerates_one_step_of_clock_drift_and_refuses_replays():
    now = 1_700_000_000
    step = totp.current_step(now)
    assert totp.verify(RFC_SECRET, totp.code_at(RFC_SECRET, step), now=now) == step
    assert totp.verify(RFC_SECRET, totp.code_at(RFC_SECRET, step - 1), now=now) == step - 1
    assert (
        totp.verify(RFC_SECRET, totp.code_at(RFC_SECRET, step + 2), now=now) is None
    )  # too far ahead
    assert (
        totp.verify(RFC_SECRET, totp.code_at(RFC_SECRET, step), now=now, last_step=step) is None
    )  # already used
    assert (
        totp.verify(RFC_SECRET, "12345", now=now) is None
        and totp.verify(RFC_SECRET, "abcdef", now=now) is None
    )
    assert (
        totp.verify(
            RFC_SECRET,
            " " + totp.code_at(RFC_SECRET, step)[:3] + " " + totp.code_at(RFC_SECRET, step)[3:],
            now=now,
        )
        == step
    )


def test_otpauth_uri_and_recovery_codes():
    uri = totp.otpauth_uri("ABC234", "owner@example.com", "Divi's Glow Studio")
    assert uri.startswith(
        "otpauth://totp/Divi%27s%20Glow%20Studio%3Aowner%40example.com?secret=ABC234"
    )
    codes = totp.new_recovery_codes()
    assert len(codes) == len(set(codes)) == 8 and all(len(c) == 11 and c[5] == "-" for c in codes)
    hashes = [totp.hash_recovery(c) for c in codes]
    left = totp.consume_recovery(hashes, codes[3].upper())  # case and dash insensitive
    assert left is not None and len(left) == 7
    assert totp.consume_recovery(left, codes[3]) is None  # single use
    assert totp.consume_recovery(left, "nope-nope0") is None


# --- sign-in flow -------------------------------------------------------------------------------------------


async def make_user(db, role="owner", email="owner@example.com") -> User:
    async with db() as s:
        u = User(name=role.title(), email=email, password_hash=hash_password(PASSWORD), role=role)
        s.add(u)
        await s.commit()
        return u


async def login(client, email="owner@example.com"):
    return await client.post(f"{AUTH}/login", json={"email": email, "password": PASSWORD})


async def enrol(client) -> tuple[str, list[str]]:
    """Sign in, turn 2FA on, return (secret, recovery codes). Leaves the client signed out afterwards."""
    assert (await login(client)).json()["mfa_required"] is False
    secret = (await client.post(f"{AUTH}/2fa/setup")).json()["secret"]
    r = await client.post(
        f"{AUTH}/2fa/enable", json={"code": totp.code_at(secret, totp.current_step())}
    )
    assert r.status_code == 200
    await client.post(f"{AUTH}/logout")
    client.cookies.clear()
    return secret, r.json()["recovery_codes"]


async def test_two_factor_setup_requires_a_valid_code_and_stores_the_secret_encrypted(db, client):
    await make_user(db)
    await login(client)
    setup = (await client.post(f"{AUTH}/2fa/setup")).json()
    assert (
        setup["otpauth_uri"].startswith("otpauth://totp/")
        and setup["secret"] in setup["otpauth_uri"]
    )
    assert (await client.get(f"{AUTH}/2fa")).json() == {"enabled": False, "recovery_codes_left": 0}
    bad = await client.post(f"{AUTH}/2fa/enable", json={"code": "000000"})
    assert bad.status_code == 422
    ok = await client.post(
        f"{AUTH}/2fa/enable", json={"code": totp.code_at(setup["secret"], totp.current_step())}
    )
    assert ok.status_code == 200 and len(ok.json()["recovery_codes"]) == 8
    assert (await client.get(f"{AUTH}/2fa")).json() == {"enabled": True, "recovery_codes_left": 8}
    assert (await client.post(f"{AUTH}/2fa/setup")).status_code == 409  # already on
    async with db() as s:
        u = await s.scalar(select(User))
        assert u.totp_secret_enc and setup["secret"] not in u.totp_secret_enc  # encrypted at rest
        assert crypto.decrypt("totp-secret", u.totp_secret_enc) == setup["secret"]
        assert all(
            c not in str(u.recovery_codes) for c in ok.json()["recovery_codes"]
        )  # only hashes stored


async def test_password_alone_no_longer_signs_in_once_two_factor_is_on(db, client):
    await make_user(db)
    secret, _ = await enrol(client)
    r = await login(client)
    assert r.status_code == 200 and r.json()["mfa_required"] is True and r.json()["mfa_token"]
    assert "id" not in {
        k for k, v in r.json().items() if v
    }  # no user details before the second factor
    assert (await client.get(f"{AUTH}/me")).status_code == 401  # no session cookies were set
    token = r.json()["mfa_token"]
    assert (
        await client.post(f"{AUTH}/login/2fa", json={"mfa_token": token, "code": "000000"})
    ).status_code == 401
    assert (await client.get(f"{AUTH}/me")).status_code == 401
    good = totp.code_at(secret, totp.current_step() + 1)
    ok = await client.post(f"{AUTH}/login/2fa", json={"mfa_token": token, "code": good})
    assert ok.status_code == 200 and ok.json()["email"] == "owner@example.com"
    assert (await client.get(f"{AUTH}/me")).status_code == 200


async def test_a_used_code_cannot_be_replayed(db, client):
    await make_user(db)
    secret, _ = await enrol(client)  # consumed the current step while enabling
    token = (await login(client)).json()["mfa_token"]
    same = totp.code_at(secret, totp.current_step())
    assert (
        await client.post(f"{AUTH}/login/2fa", json={"mfa_token": token, "code": same})
    ).status_code == 401
    nxt = totp.code_at(secret, totp.current_step() + 1)
    assert (
        await client.post(f"{AUTH}/login/2fa", json={"mfa_token": token, "code": nxt})
    ).status_code == 200
    client.cookies.clear()
    token2 = (await login(client)).json()["mfa_token"]
    assert (
        await client.post(f"{AUTH}/login/2fa", json={"mfa_token": token2, "code": nxt})
    ).status_code == 401


async def test_the_second_step_token_is_not_a_session_and_bad_tokens_are_rejected(db, client):
    u = await make_user(db)
    await enrol(client)
    mfa = create_token(str(u.id), u.role, "mfa")
    client.cookies.set("dgs_access", mfa)  # wrong token kind in the session cookie
    assert (await client.get(f"{AUTH}/me")).status_code == 401
    client.cookies.clear()
    for bad in (
        "garbage",
        create_token(str(u.id), u.role, "access"),
        create_token(str(u.id), u.role, "refresh"),
    ):
        r = await client.post(f"{AUTH}/login/2fa", json={"mfa_token": bad, "code": "123456"})
        assert r.status_code == 401


async def test_recovery_codes_work_once(db, client):
    await make_user(db)
    _, codes = await enrol(client)
    token = (await login(client)).json()["mfa_token"]
    assert (
        await client.post(f"{AUTH}/login/2fa", json={"mfa_token": token, "code": codes[0]})
    ).status_code == 200
    assert (await client.get(f"{AUTH}/2fa")).json()["recovery_codes_left"] == 7
    client.cookies.clear()
    token = (await login(client)).json()["mfa_token"]
    assert (
        await client.post(f"{AUTH}/login/2fa", json={"mfa_token": token, "code": codes[0]})
    ).status_code == 401


async def test_turning_it_off_needs_the_password_and_a_code(db, client):
    await make_user(db)
    _, codes = await enrol(client)
    token = (await login(client)).json()["mfa_token"]
    await client.post(f"{AUTH}/login/2fa", json={"mfa_token": token, "code": codes[0]})
    wrong_pw = await client.post(
        f"{AUTH}/2fa/disable", json={"password": "nope-nope-nope-1", "code": codes[1]}
    )
    assert wrong_pw.status_code == 403
    wrong_code = await client.post(
        f"{AUTH}/2fa/disable", json={"password": PASSWORD, "code": "000000"}
    )
    assert wrong_code.status_code == 403
    assert (
        await client.post(f"{AUTH}/2fa/disable", json={"password": PASSWORD, "code": codes[1]})
    ).status_code == 204
    client.cookies.clear()
    assert (await login(client)).json()["mfa_required"] is False  # back to password only


async def test_owner_can_reset_a_teammates_two_factor_but_staff_cannot(db, client, login_as):
    staff = await make_user(db, "staff", "teammate@example.com")
    async with db() as s:
        u = await s.get(User, staff.id)
        u.totp_enabled, u.totp_secret_enc, u.recovery_codes = (
            True,
            crypto.encrypt("totp-secret", "ABC234"),
            ["x"],
        )
        await s.commit()
    await login_as("staff")
    assert (await client.post(f"/api/v1/admin/users/{staff.id}/2fa/reset")).status_code == 403
    await login_as("owner")
    users = {u["email"]: u for u in (await client.get("/api/v1/admin/users")).json()}
    assert users["teammate@example.com"]["two_factor"] is True
    r = await client.post(f"/api/v1/admin/users/{staff.id}/2fa/reset")
    assert r.status_code == 200 and r.json()["two_factor"] is False
    async with db() as s:
        u = await s.get(User, staff.id)
        assert (u.totp_enabled, u.totp_secret_enc, u.recovery_codes) == (False, None, None)
    assert (
        await client.post("/api/v1/admin/users/3f2b1c9e-0000-4000-8000-000000000000/2fa/reset")
    ).status_code == 404


# --- enquiry -> booking --------------------------------------------------------------------------------------

E = "/api/v1/admin/enquiries"


async def enquiry(client, **extra) -> str:
    body = {
        "name": "Priya Raman",
        "phone": "9876543210",
        "email": "priya@example.com",
        "message": "Need bridal makeup",
        **extra,
    }
    assert (await client.post("/api/v1/enquiries", json=body)).status_code in (200, 201)
    return ""


async def first_enquiry_id(db) -> str:
    async with db() as s:
        return str((await s.scalar(select(Enquiry).order_by(Enquiry.created_at))).id)


async def test_an_enquiry_becomes_a_booking_through_the_normal_rules(db, client, login_as, spy):
    svc = await make_service(db, mode="request")
    await enquiry(client, tracking={"utm_source": "Instagram", "consent": False})
    await login_as("staff")
    eid = await first_enquiry_id(db)
    day = "2031-06-10"
    r = await client.post(
        f"{E}/{eid}/convert",
        json={"booking_type": "service", "service_id": str(svc.id), "event_date": day},
    )
    assert (
        r.status_code == 201
        and r.json()["status"] == "pending_approval"
        and r.json()["ref_code"].startswith("DGS-")
    )
    async with db() as s:
        e = await s.get(Enquiry, eid)
        b = await s.scalar(select(Booking))
        assert (e.status, str(e.booking_id)) == ("converted", str(b.id))
        assert (
            b.source == "instagram"
            and b.notes == "Need bridal makeup"
            and b.event_date.isoformat() == day
        )
    again = await client.post(
        f"{E}/{eid}/convert",
        json={"booking_type": "service", "service_id": str(svc.id), "event_date": day},
    )
    assert again.status_code == 409


async def test_conversion_respects_capacity_and_validates_input(db, client, login_as):
    svc = await make_service(db, mode="request", max_per_day=1)
    await enquiry(client)
    await enquiry(client, name="Anu Devi", phone="9876543211")
    await login_as("staff")
    async with db() as s:
        ids = [str(e.id) for e in await s.scalars(select(Enquiry).order_by(Enquiry.created_at))]
    payload = {"booking_type": "service", "service_id": str(svc.id), "event_date": "2031-06-11"}
    assert (await client.post(f"{E}/{ids[0]}/convert", json=payload)).status_code == 201
    full = await client.post(f"{E}/{ids[1]}/convert", json=payload)  # the same day is taken
    assert full.status_code == 409 and full.json()["detail"]["code"]
    assert (
        await client.post(
            f"{E}/{ids[1]}/convert", json={"booking_type": "service", "service_id": str(svc.id)}
        )
    ).status_code == 422
    assert (
        await client.post(f"{E}/3f2b1c9e-0000-4000-8000-000000000000/convert", json=payload)
    ).status_code == 404
    async with db() as s:
        assert (await s.get(Enquiry, ids[1])).status == "new"  # a failed conversion changes nothing


async def test_an_enquiry_can_enrol_into_a_class_and_needs_login(db, client, login_as):
    batch = await make_batch(db, capacity=2)
    await enquiry(client)
    eid = await first_enquiry_id(db)
    assert (
        await client.post(
            f"{E}/{eid}/convert", json={"booking_type": "class", "class_batch_id": str(batch.id)}
        )
    ).status_code == 401
    await login_as("staff")
    r = await client.post(
        f"{E}/{eid}/convert", json={"booking_type": "class", "class_batch_id": str(batch.id)}
    )
    assert r.status_code == 201


# --- gallery: bulk add + reorder ----------------------------------------------------------------------------

G = "/api/v1/admin/gallery"


async def test_bulk_add_appends_in_order_and_validates(db, client, login_as, spy):
    await login_as("staff")
    ids = [await media(db, f"m{i}") for i in range(3)]
    r = await client.post(f"{G}/bulk", json={"category": "bridal", "media_ids": ids})
    assert r.status_code == 201
    out = r.json()
    assert [x["media_id"] for x in out] == ids
    assert [x["sort_order"] for x in out] == sorted(x["sort_order"] for x in out) and len(
        {x["sort_order"] for x in out}
    ) == 3
    more = await client.post(
        f"{G}/bulk", json={"category": "party", "media_ids": [await media(db, "m9")]}
    )
    assert more.json()[0]["sort_order"] > out[-1]["sort_order"]  # appended after the existing items
    assert ("gallery",) in spy
    assert (
        await client.post(f"{G}/bulk", json={"category": "bridal", "media_ids": [ids[0], ids[0]]})
    ).status_code == 422
    assert (
        await client.post(
            f"{G}/bulk",
            json={"category": "bridal", "media_ids": ["3f2b1c9e-0000-4000-8000-000000000000"]},
        )
    ).status_code == 422
    assert (
        await client.post(f"{G}/bulk", json={"category": "nonsense", "media_ids": ids})
    ).status_code == 422
    assert (
        await client.post(f"{G}/bulk", json={"category": "bridal", "media_ids": []})
    ).status_code == 422


async def test_reorder_saves_the_new_order(db, client, login_as):
    await login_as("staff")
    ids = [await media(db, f"r{i}") for i in range(3)]
    items = (await client.post(f"{G}/bulk", json={"category": "bridal", "media_ids": ids})).json()
    new_order = [items[2]["id"], items[0]["id"], items[1]["id"]]
    assert (await client.post(f"{G}/reorder", json={"ids": new_order})).status_code == 204
    listed = [g["id"] for g in (await client.get(G)).json()]
    assert listed == new_order
    async with db() as s:
        assert [
            str(g.id) for g in await s.scalars(select(GalleryItem).order_by(GalleryItem.sort_order))
        ] == new_order
