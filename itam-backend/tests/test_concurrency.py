from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from threading import Barrier

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError

from itam.auth import utcnow
from itam.db import SessionLocal
from itam.main import app
from itam.models import Activity, ActivitySession, Attendance, Registration, XPTransaction
from tests.conftest import create_user, session_headers


def current_activity(db, capacity=1):
    now = utcnow()
    activity = Activity(
        title="Concurrency demo",
        kind="event",
        participation="one_click",
        status="published",
        capacity=capacity,
    )
    activity.sessions = [
        ActivitySession(
            starts_at=now - timedelta(minutes=5),
            ends_at=now + timedelta(hours=1),
            checkin_opens_at=now - timedelta(minutes=10),
            checkin_closes_at=now + timedelta(minutes=45),
        )
    ]
    db.add(activity)
    db.commit()
    return activity


def parallel_requests(path, all_headers, *, method="put", body=None):
    barrier = Barrier(len(all_headers))

    def run(headers):
        with TestClient(app) as client:
            barrier.wait(timeout=10)
            result = getattr(client, method)(path, headers=headers, json=body or {})
            return result.status_code, result.json()

    with ThreadPoolExecutor(max_workers=len(all_headers)) as pool:
        return list(pool.map(run, all_headers))


def test_eight_users_compete_for_last_seat(db):
    activity = current_activity(db)
    all_headers = [
        session_headers(db, create_user(db, 200000 + i, f"Concurrent {i}")) for i in range(8)
    ]
    results = parallel_requests(f"/api/v1/activities/{activity.id}/registration", all_headers)
    assert [status for status, _ in results].count(200) == 1, results
    assert [status for status, _ in results].count(409) == 7, results
    assert (
        db.scalar(
            select(func.count()).select_from(Registration).where(Registration.status == "confirmed")
        )
        == 1
    )


def test_duplicate_concurrent_checkin_has_one_attendance_and_award(
    client, db, headers, admin_headers
):
    activity = current_activity(db)
    session_id = activity.sessions[0].id
    assert (
        client.put(
            f"/api/v1/activities/{activity.id}/registration", headers=headers, json={}
        ).status_code
        == 200
    )
    issued = client.post(
        f"/api/v1/sessions/{session_id}/checkin-tokens", headers=admin_headers, json={}
    )
    assert issued.status_code == 201, issued.text
    results = parallel_requests(
        "/api/v1/checkins", [headers] * 6, method="post", body={"token": issued.json()["token"]}
    )
    assert all(status == 200 for status, _ in results), results
    assert len({data["id"] for _, data in results}) == 1
    assert db.scalar(select(func.count()).select_from(Attendance)) == 1
    assert db.scalar(select(func.sum(XPTransaction.amount))) == 10


def test_direct_sql_capacity_guard_and_lowering_limit(db, user, user2):
    activity = current_activity(db)
    db.add(Registration(user_id=user.id, activity_id=activity.id, status="pending"))
    db.commit()
    db.add(Registration(user_id=user2.id, activity_id=activity.id, status="confirmed"))
    with pytest.raises(IntegrityError):
        db.commit()
    db.rollback()
    activity.capacity = 2
    db.commit()
    db.add(Registration(user_id=user2.id, activity_id=activity.id, status="confirmed"))
    db.commit()
    activity.capacity = 1
    with pytest.raises(IntegrityError):
        db.commit()
    db.rollback()


def test_attendance_award_failure_rolls_back(client, db, headers, admin_headers, monkeypatch):
    from sqlalchemy.orm import Session

    activity = current_activity(db)
    assert (
        client.put(
            f"/api/v1/activities/{activity.id}/registration", headers=headers, json={}
        ).status_code
        == 200
    )
    token = client.post(
        f"/api/v1/sessions/{activity.sessions[0].id}/checkin-tokens", headers=admin_headers, json={}
    ).json()["token"]
    real_add = Session.add

    def reject_award(self, instance, *args, **kwargs):
        if isinstance(instance, XPTransaction):
            raise RuntimeError("Injected award failure")
        return real_add(self, instance, *args, **kwargs)

    monkeypatch.setattr(Session, "add", reject_award)
    with pytest.raises(RuntimeError, match="Injected award failure"):
        client.post("/api/v1/checkins", headers=headers, json={"token": token})
    with SessionLocal() as fresh:
        assert fresh.scalar(select(func.count()).select_from(Attendance)) == 0
        assert fresh.scalar(select(func.count()).select_from(XPTransaction)) == 0


def test_limiter_has_independent_pool_when_business_pool_is_full():
    from sqlalchemy import text

    from itam.auth import rate_limit_request
    from itam.db import engine

    connections = [engine.connect() for _ in range(10)]
    try:
        for connection in connections:
            connection.execute(text("SELECT 1"))
        with ThreadPoolExecutor(max_workers=10) as pool:
            jobs = [
                pool.submit(rate_limit_request, str(i), "pool_regression", 20) for i in range(10)
            ]
            for job in jobs:
                job.result(timeout=10)
    finally:
        for connection in connections:
            connection.close()
