from datetime import timedelta

from sqlalchemy import func, select

from itam.auth import hash_token, utcnow
from itam.models import (
    Activity,
    ActivitySession,
    Attendance,
    CheckinToken,
    FormQuestion,
    XPTransaction,
)


def make_activity(db, *, participation="one_click", start=None, **kwargs):
    now = utcnow()
    start = start or now
    activity = Activity(
        title="Synthetic participation fixture",
        kind="event",
        participation=participation,
        status="published",
        **kwargs,
    )
    activity.sessions = [
        ActivitySession(
            starts_at=start,
            ends_at=start + timedelta(hours=1),
            checkin_opens_at=start - timedelta(minutes=10),
            checkin_closes_at=start + timedelta(hours=1),
        )
    ]
    db.add(activity)
    db.commit()
    return activity


def test_pending_reserves_capacity_and_cancellation_releases(db, client, headers, headers2):
    activity = make_activity(db, participation="application", capacity=1)
    path = f"/api/v1/activities/{activity.id}/registration"
    first = client.put(path, json={}, headers=headers)
    assert first.status_code == 200
    assert first.json()["status"] == "pending"
    assert client.put(path, json={}, headers=headers).json()["id"] == first.json()["id"]
    assert client.put(path, json={}, headers=headers2).status_code == 409
    assert client.delete(path, headers=headers).status_code == 200
    second = client.put(path, json={}, headers=headers2)
    assert second.status_code == 200
    assert second.json()["status"] == "pending"


def test_application_answers_validate_keys_required_and_length(db, client, headers):
    activity = make_activity(db, participation="application")
    db.add(
        FormQuestion(activity_id=activity.id, key="why", label="Why?", required=True, max_length=4)
    )
    db.commit()
    path = f"/api/v1/activities/{activity.id}/registration"
    for answers in ({}, {"unknown": "x"}, {"why": "     "}, {"why": "12345"}):
        assert client.put(path, json={"answers": answers}, headers=headers).status_code == 422
    response = client.put(path, json={"answers": {"why": "yes"}}, headers=headers)
    assert response.status_code == 200
    assert response.json()["status"] == "pending"


def test_completed_and_ineligible_registration_rejected(db, client, headers):
    ended = make_activity(db, start=utcnow() - timedelta(days=1))
    restricted = make_activity(db, faculty="Unrelated faculty")
    assert (
        client.put(
            f"/api/v1/activities/{ended.id}/registration", json={}, headers=headers
        ).status_code
        == 409
    )
    assert (
        client.put(
            f"/api/v1/activities/{restricted.id}/registration", json={}, headers=headers
        ).status_code
        == 403
    )


def test_registration_decision_and_reactivation(db, client, headers, admin_headers):
    activity = make_activity(db, participation="application", capacity=1)
    path = f"/api/v1/activities/{activity.id}/registration"
    original = client.put(path, json={}, headers=headers).json()
    decision = f"/api/v1/registrations/{original['id']}"
    assert client.patch(decision, json={"status": "confirmed"}, headers=headers).status_code == 403
    assert (
        client.patch(decision, json={"status": "rejected"}, headers=admin_headers).json()["status"]
        == "rejected"
    )
    repeated = client.put(path, json={}, headers=headers).json()
    assert repeated["id"] == original["id"]
    assert repeated["status"] == "pending"
    assert (
        client.patch(decision, json={"status": "confirmed"}, headers=admin_headers).json()["status"]
        == "confirmed"
    )
    assert (
        client.patch(decision, json={"status": "rejected"}, headers=admin_headers).status_code
        == 409
    )


def test_plans_and_schedule_keep_distinct_registration_status(db, client, headers):
    activity = make_activity(db, participation="application")
    activity_id = activity.id
    assert client.put(f"/api/v1/me/plans/{activity_id}", headers=headers).status_code == 200
    assert (
        client.put(
            f"/api/v1/activities/{activity_id}/registration", json={}, headers=headers
        ).status_code
        == 200
    )
    assert (
        client.delete(f"/api/v1/activities/{activity_id}/registration", headers=headers).status_code
        == 200
    )
    plan = client.get("/api/v1/me/plans", headers=headers).json()["items"][0]
    assert plan["planned"] is True
    assert plan["registration_status"] == "cancelled"
    now = utcnow()
    params = {
        "from": (now - timedelta(hours=1)).isoformat(),
        "to": (now + timedelta(days=1)).isoformat(),
    }
    response = client.get("/api/v1/me/schedule", params=params, headers=headers)
    assert response.status_code == 200
    assert response.json()["items"][0]["registration_status"] == "cancelled"
    assert (
        client.get(
            "/api/v1/me/schedule",
            params={"from": "2026-01-01T00:00:00", "to": "2026-01-02T00:00:00"},
            headers=headers,
        ).status_code
        == 422
    )


def test_checkin_confirmed_requirement_idempotence_and_xp(db, client, headers, admin_headers, user):
    activity = make_activity(db)
    session_id = activity.sessions[0].id
    issued = client.post(
        f"/api/v1/sessions/{session_id}/checkin-tokens", json={}, headers=admin_headers
    )
    assert issued.status_code == 201
    token = issued.json()["token"]
    record = db.scalar(select(CheckinToken).where(CheckinToken.session_id == session_id))
    assert record.token_hash == hash_token(token)
    assert record.token_hash != token
    assert (
        client.post("/api/v1/checkins", json={"token": token}, headers=headers).status_code == 403
    )
    assert (
        client.put(
            f"/api/v1/activities/{activity.id}/registration", json={}, headers=headers
        ).status_code
        == 200
    )
    first = client.post("/api/v1/checkins", json={"token": token}, headers=headers)
    second = client.post("/api/v1/checkins", json={"token": token}, headers=headers)
    assert first.status_code == 200
    assert second.json()["id"] == first.json()["id"]
    assert (
        db.scalar(select(func.count()).select_from(Attendance).where(Attendance.user_id == user.id))
        == 1
    )
    assert (
        db.scalar(select(func.sum(XPTransaction.amount)).where(XPTransaction.user_id == user.id))
        == 10
    )
    assert client.get("/api/v1/me/passport", headers=headers).json()["xp"] == 10


def test_open_checkin_window_expiry_and_token_bound(db, client, headers, admin_headers, admin):
    activity = make_activity(db, participation="open")
    session_id = activity.sessions[0].id
    assert (
        client.post(
            f"/api/v1/sessions/{session_id}/checkin-tokens",
            json={"ttl_seconds": 301},
            headers=admin_headers,
        ).status_code
        == 422
    )
    expired = "e" * 43
    db.add(
        CheckinToken(
            session_id=session_id,
            token_hash=hash_token(expired),
            expires_at=utcnow() - timedelta(seconds=1),
            created_by=admin.id,
        )
    )
    db.commit()
    assert (
        client.post("/api/v1/checkins", json={"token": expired}, headers=headers).status_code == 410
    )
    issued = client.post(
        f"/api/v1/sessions/{session_id}/checkin-tokens", json={}, headers=admin_headers
    )
    assert (
        client.post(
            "/api/v1/checkins", json={"token": issued.json()["token"]}, headers=headers
        ).status_code
        == 200
    )
    future = make_activity(db, participation="open", start=utcnow() + timedelta(days=1))
    assert (
        client.post(
            f"/api/v1/sessions/{future.sessions[0].id}/checkin-tokens",
            json={},
            headers=admin_headers,
        ).status_code
        == 409
    )


def test_pending_application_edit_validation_ownership_and_readback(
    db, client, headers, headers2, admin_headers
):
    activity = make_activity(db, participation="application", capacity=1)
    db.add(
        FormQuestion(activity_id=activity.id, key="why", label="Why?", required=True, max_length=4)
    )
    db.commit()
    path = f"/api/v1/activities/{activity.id}/registration"
    created = client.put(path, json={"answers": {"why": "old"}}, headers=headers)
    assert created.status_code == 200
    registration_id = created.json()["id"]
    assert created.json()["answers"] == {"why": "old"}
    assert (
        client.patch(path, json={"answers": {"why": "steal"}}, headers=headers2).status_code == 404
    )
    for answers in ({}, {"why": "12345"}, {"why": "yes", "other": "x"}):
        assert client.patch(path, json={"answers": answers}, headers=headers).status_code == 422
    edited = client.patch(path, json={"answers": {"why": "new"}}, headers=headers)
    assert edited.status_code == 200
    assert edited.json()["id"] == registration_id
    assert edited.json()["status"] == "pending"
    assert edited.json()["answers"] == {"why": "new"}
    mine = client.get("/api/v1/me/registrations", headers=headers).json()
    assert mine["total"] == 1
    assert mine["items"][0]["answers"] == {"why": "new"}
    assert client.get("/api/v1/me/registrations", headers=headers2).json()["total"] == 0
    decided = client.patch(
        f"/api/v1/registrations/{registration_id}",
        json={"status": "confirmed"},
        headers=admin_headers,
    )
    assert decided.json()["answers"] == {"why": "new"}
    assert client.patch(path, json={"answers": {"why": "late"}}, headers=headers).status_code == 409


def test_participation_inputs_reject_spoofed_identity(db, client, headers, admin_headers):
    activity = make_activity(db, participation="application")
    path = f"/api/v1/activities/{activity.id}/registration"
    assert (
        client.put(path, json={"answers": {}, "user_id": 999}, headers=headers).status_code == 422
    )
    created = client.put(path, json={}, headers=headers)
    assert (
        client.patch(path, json={"answers": {}, "user_id": 999}, headers=headers).status_code == 422
    )
    assert (
        client.patch(
            f"/api/v1/registrations/{created.json()['id']}",
            json={"status": "confirmed", "user_id": 999},
            headers=admin_headers,
        ).status_code
        == 422
    )
    assert (
        client.post(
            f"/api/v1/sessions/{activity.sessions[0].id}/checkin-tokens",
            json={"created_by": 999},
            headers=admin_headers,
        ).status_code
        == 422
    )
    assert (
        client.post(
            "/api/v1/checkins", json={"token": "x" * 43, "user_id": 999}, headers=headers
        ).status_code
        == 422
    )


def test_organizer_pending_queue_includes_answers_and_rejects_members(
    db, client, headers, headers2, admin_headers
):
    activity = make_activity(db, participation="application")
    db.add(
        FormQuestion(activity_id=activity.id, key="why", label="Why?", required=True, max_length=20)
    )
    db.commit()
    registration_path = f"/api/v1/activities/{activity.id}/registration"
    first = client.put(registration_path, json={"answers": {"why": "review me"}}, headers=headers)
    second = client.put(registration_path, json={"answers": {"why": "next"}}, headers=headers2)
    queue = f"/api/v1/activities/{activity.id}/registrations"
    assert first.status_code == second.status_code == 200
    assert client.get(queue, headers=headers).status_code == 403
    response = client.get(
        queue, params={"status": "pending", "limit": 1, "offset": 1}, headers=admin_headers
    )
    assert response.status_code == 200
    assert response.json()["total"] == 2
    assert response.json()["items"][0]["id"] == second.json()["id"]
    assert response.json()["items"][0]["answers"] == {"why": "next"}
    assert (
        client.get(queue, params={"status": "confirmed"}, headers=admin_headers).json()["total"]
        == 0
    )
