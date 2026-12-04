"""Recorded lessons: private video, owner upload, student sign-in by booking ref + phone, enrolment-only access."""

import uuid

import pytest

from app.db.models import Booking, Class, ClassBatch, Customer
from app.main import app
from app.routers.deps import current_user
from app.services.storage import get_storage
from tests.booking_helpers import make_batch
from tests.fakes import FakeStorage

L = "/api/v1/admin/lessons"
S = "/api/v1/student"


@pytest.fixture
def storage():
    fake = FakeStorage()
    app.dependency_overrides[get_storage] = lambda: fake
    yield fake
    app.dependency_overrides.pop(get_storage, None)


async def enrol(
    db, batch: ClassBatch, status="confirmed", phone="9876543210", ref="DGS-STU1"
) -> Customer:
    async with db() as s:
        c = Customer(name="Student One", phone=phone)
        s.add(c)
        await s.flush()
        s.add(
            Booking(
                ref_code=ref,
                customer_id=c.id,
                booking_type="class",
                class_batch_id=batch.id,
                status=status,
                subtotal_paise=1,
                total_paise=1,
                advance_paise=1,
            )
        )
        await s.commit()
        return c


async def make_lesson(
    client, login_as, storage, class_id, publish=True, title="Lesson one: pleats"
):
    if current_user not in app.dependency_overrides:
        await login_as("owner")
    r = await client.post(L, json={"class_id": str(class_id), "title": title})
    assert r.status_code == 201, r.text
    lid = r.json()["id"]
    pre = await client.post(
        f"{L}/{lid}/video/presign", json={"content_type": "video/mp4", "size": 1000}
    )
    key = pre.json()["key"]
    storage.objects[key] = b"video"
    done = await client.post(f"{L}/{lid}/video/complete", json={"key": key})
    assert done.status_code == 200 and done.json()["has_video"] is True
    if publish:
        put = await client.put(
            f"{L}/{lid}", json={"class_id": str(class_id), "title": title, "is_published": True}
        )
        assert put.status_code == 200
    return lid, key


async def test_only_the_owner_manages_lessons(db, client, login_as):
    assert (await client.get(L)).status_code == 401
    await login_as("staff")
    assert (await client.get(L)).status_code == 403


async def test_publish_needs_a_video_and_video_must_be_mp4_and_within_size(
    db, client, login_as, storage
):
    batch = await make_batch(db)
    await login_as("owner")
    r = await client.post(L, json={"class_id": str(batch.class_id), "title": "No video yet"})
    lid = r.json()["id"]
    early = await client.put(
        f"{L}/{lid}",
        json={"class_id": str(batch.class_id), "title": "No video yet", "is_published": True},
    )
    assert early.status_code == 422
    bad = await client.post(
        f"{L}/{lid}/video/presign", json={"content_type": "video/webm", "size": 10}
    )
    assert bad.status_code == 422
    big = await client.post(
        f"{L}/{lid}/video/presign", json={"content_type": "video/mp4", "size": 600 * 1024 * 1024}
    )
    assert big.status_code == 413
    missing = await client.post(
        f"{L}/{lid}/video/complete", json={"key": f"lessons/{uuid.uuid4()}.mp4"}
    )
    assert missing.status_code == 404
    junk = await client.post(f"{L}/{lid}/video/complete", json={"key": "../../etc/passwd"})
    assert junk.status_code == 422


async def test_enrolled_student_signs_in_and_gets_a_signed_link_others_do_not(
    db, client, login_as, storage
):
    batch = await make_batch(db)
    async with db() as s:  # a second, different class
        second = Class(name="[DEMO] Draping", slug="demo-draping", fee_paise=100)
        s.add(second)
        await s.commit()
        other_class_id = second.id
    lid, key = await make_lesson(client, login_as, storage, batch.class_id)
    other_lid, _ = await make_lesson(
        client, login_as, storage, other_class_id, title="Other class lesson"
    )
    await enrol(db, batch)

    # wrong details: one generic answer
    for body in (
        {"ref_code": "DGS-STU1", "phone": "9000000000"},
        {"ref_code": "DGS-NOPE", "phone": "9876543210"},
    ):
        assert (await client.post(f"{S}/login", json=body)).status_code == 401
    assert (await client.get(f"{S}/classes")).status_code == 401  # not signed in

    ok = await client.post(f"{S}/login", json={"ref_code": "dgs-stu1", "phone": "98765 43210"})
    assert ok.status_code == 200 and ok.json()["name"] == "Student One"
    assert "httponly" in ok.headers["set-cookie"].lower()

    courses = (await client.get(f"{S}/classes")).json()
    assert len(courses) == 1 and courses[0]["lessons"][0]["id"] == lid  # only the enrolled class
    assert "video_key" not in str(courses)

    v = await client.get(f"{S}/lessons/{lid}/video")
    assert v.status_code == 200 and key in v.json()["url"] and v.json()["expires_in"] == 600
    assert (
        await client.get(f"{S}/lessons/{other_lid}/video")
    ).status_code == 404  # not enrolled in that class

    await client.post(f"{S}/logout")
    client.cookies.clear()
    assert (await client.get(f"{S}/lessons/{lid}/video")).status_code == 401


async def test_unconfirmed_bookings_cannot_sign_in_and_unpublished_lessons_are_hidden(
    db, client, login_as, storage
):
    batch = await make_batch(db)
    await make_lesson(client, login_as, storage, batch.class_id, publish=False)
    await enrol(db, batch, status="awaiting_payment")
    assert (
        await client.post(f"{S}/login", json={"ref_code": "DGS-STU1", "phone": "9876543210"})
    ).status_code == 401

    async with db() as s:  # confirm it
        b = (await s.execute(__import__("sqlalchemy").select(Booking))).scalars().one()
        b.status = "confirmed"
        await s.commit()
    assert (
        await client.post(f"{S}/login", json={"ref_code": "DGS-STU1", "phone": "9876543210"})
    ).status_code == 200
    assert (await client.get(f"{S}/classes")).json()[0]["lessons"] == []  # draft lesson not shown


async def test_service_bookings_do_not_unlock_class_videos(db, client):
    from tests.booking_helpers import make_service

    svc = await make_service(db)
    async with db() as s:
        c = Customer(name="Bride", phone="9876543211")
        s.add(c)
        await s.flush()
        s.add(
            Booking(
                ref_code="DGS-SVC1",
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
    assert (
        await client.post(f"{S}/login", json={"ref_code": "DGS-SVC1", "phone": "9876543211"})
    ).status_code == 401


async def test_deleting_a_lesson_removes_the_video(db, client, login_as, storage):
    batch = await make_batch(db)
    lid, key = await make_lesson(client, login_as, storage, batch.class_id)
    assert key in storage.objects
    assert (await client.delete(f"{L}/{lid}")).status_code == 204
    assert key not in storage.objects
