from datetime import timedelta

from itam.auth import utcnow
from itam.models import Activity, ActivitySession, ActivityTag, Plan, Registration


def make_activity(db, **kwargs):
    start = kwargs.pop("starts_at", utcnow() + timedelta(days=1))
    activity = Activity(
        title="Synthetic activity",
        kind="event",
        participation="one_click",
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


def test_catalog_publication_filters_and_pagination(db, client, headers, user):
    first = make_activity(db)
    second = make_activity(db)
    first.tags = [ActivityTag(tag="python")]
    draft = Activity(title="Draft secret", kind="club", participation="open", status="draft")
    db.add_all([draft, Plan(user_id=user.id, activity_id=first.id)])
    db.commit()
    response = client.get("/api/v1/activities?tag=python&planned_only=true", headers=headers)
    assert response.status_code == 200
    assert response.json()["total"] == 1
    assert response.json()["items"][0]["id"] == first.id
    assert response.json()["items"][0]["planned"] is True
    response = client.get("/api/v1/activities?limit=1&offset=1", headers=headers)
    assert response.json()["total"] == 2
    assert response.json()["items"][0]["id"] == second.id
    assert client.get(f"/api/v1/activities/{draft.id}", headers=headers).status_code == 404
    assert client.get("/api/v1/activities?limit=101", headers=headers).status_code == 422


def test_available_catalog_excludes_pending_full_ended_and_ineligible(
    db, client, headers, user, user2
):
    full = make_activity(db, capacity=1)
    ended = make_activity(db, starts_at=utcnow() - timedelta(days=1))
    restricted = make_activity(db, university="Other university")
    matching = make_activity(db, university="  " + user.university.upper() + "  ")
    db.add(Registration(activity_id=full.id, user_id=user2.id, status="pending"))
    db.commit()
    response = client.get("/api/v1/activities?available_only=true", headers=headers)
    assert response.status_code == 200
    ids = {item["id"] for item in response.json()["items"]}
    assert matching.id in ids
    assert not ids.intersection({full.id, ended.id, restricted.id})


def test_organizer_creation_and_session_validation(client, headers, admin_headers):
    now = utcnow()
    payload = {
        "title": "Synthetic workshop",
        "kind": "event",
        "participation": "application",
        "status": "published",
        "questions": [{"key": "why", "label": "Why?", "required": True, "max_length": 10}],
        "sessions": [
            {
                "starts_at": (now + timedelta(hours=1)).isoformat(),
                "ends_at": (now + timedelta(hours=2)).isoformat(),
                "checkin_opens_at": now.isoformat(),
                "checkin_closes_at": (now + timedelta(hours=2)).isoformat(),
            }
        ],
    }
    assert client.post("/api/v1/activities", json=payload, headers=headers).status_code == 403
    response = client.post("/api/v1/activities", json=payload, headers=admin_headers)
    assert response.status_code == 201
    assert len(response.json()["questions"]) == 1
    activity_id = response.json()["id"]
    invalid = {
        "starts_at": now.isoformat(),
        "ends_at": now.isoformat(),
        "checkin_opens_at": now.isoformat(),
        "checkin_closes_at": now.isoformat(),
    }
    assert (
        client.post(
            f"/api/v1/activities/{activity_id}/sessions", json=invalid, headers=admin_headers
        ).status_code
        == 422
    )


def test_description_search_and_explicit_institution_filters(db, client, headers):
    wanted = make_activity(
        db,
        description="Only here: distributed tracing 100% complete",
        university=" Straße University ",
        faculty=" Engineering ",
    )
    other = make_activity(
        db,
        description="Distributed tracing 100% complete",
        university="Other",
        faculty="Engineering",
    )
    make_activity(db)
    params = {
        "q": "tracing 100%",
        "university": "STRASSE UNIVERSITY",
        "faculty": " engineering ",
        "limit": 1,
    }
    response = client.get("/api/v1/activities", params=params, headers=headers)
    assert response.status_code == 200
    assert response.json()["total"] == 1
    assert response.json()["items"][0]["id"] == wanted.id
    response = client.get(
        "/api/v1/activities",
        params={"faculty": "ENGINEERING", "limit": 1, "offset": 1},
        headers=headers,
    )
    assert response.json()["total"] == 2
    assert response.json()["items"][0]["id"] == other.id
    assert (
        client.get("/api/v1/activities", params={"university": "Missing"}, headers=headers).json()[
            "total"
        ]
        == 0
    )


def test_organizer_input_models_reject_unknown_fields(client, admin_headers):
    now = utcnow()
    session = {
        "starts_at": now.isoformat(),
        "ends_at": (now + timedelta(hours=1)).isoformat(),
        "checkin_opens_at": now.isoformat(),
        "checkin_closes_at": (now + timedelta(hours=1)).isoformat(),
    }
    base = {
        "title": "Synthetic strict input",
        "kind": "event",
        "participation": "application",
        "sessions": [session],
    }
    for payload in (
        {**base, "user_id": 12345},
        {**base, "sessions": [{**session, "created_by": 12345}]},
        {**base, "questions": [{"key": "why", "label": "Why?", "unknown": True}]},
    ):
        assert (
            client.post("/api/v1/activities", json=payload, headers=admin_headers).status_code
            == 422
        )


def test_organizer_lifecycle_capacity_and_cancellation(
    db, client, headers, headers2, admin_headers
):
    activity = make_activity(db, capacity=2)
    path = f"/api/v1/activities/{activity.id}"
    registration_path = path + "/registration"
    session_id = activity.sessions[0].id
    # make_activity's session is tomorrow, so open its check-in window now.
    session = activity.sessions[0]
    session.checkin_opens_at = utcnow() - timedelta(minutes=1)
    db.commit()
    issued = client.post(
        f"/api/v1/sessions/{session_id}/checkin-tokens", json={}, headers=admin_headers
    )
    assert issued.status_code == 201
    assert client.put(registration_path, json={}, headers=headers).status_code == 200
    assert client.put(registration_path, json={}, headers=headers2).status_code == 200
    assert client.patch(path, json={"capacity": 1}, headers=headers).status_code == 403
    assert client.patch(path, json={"capacity": 1}, headers=admin_headers).status_code == 409
    assert (
        client.patch(
            path, json={"title": "unauthorized mass update"}, headers=admin_headers
        ).status_code
        == 422
    )
    assert client.patch(path, json={"status": None}, headers=admin_headers).status_code == 422
    lowered = client.patch(path, json={"capacity": None}, headers=admin_headers)
    assert lowered.status_code == 200
    assert lowered.json()["capacity"] is None
    cancelled = client.patch(path, json={"status": "cancelled"}, headers=admin_headers)
    assert cancelled.status_code == 200
    assert cancelled.json()["status"] == "cancelled"
    assert client.put(registration_path, json={}, headers=headers).status_code == 404
    assert (
        client.post(
            "/api/v1/checkins", json={"token": issued.json()["token"]}, headers=headers
        ).status_code
        == 404
    )
    assert client.delete(registration_path, headers=headers).status_code == 200
    mine = client.get("/api/v1/me/registrations", headers=headers).json()["items"]
    assert mine[0]["status"] == "cancelled"
