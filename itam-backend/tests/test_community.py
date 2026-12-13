from sqlalchemy import select

from itam.models import Mentor, MentorRequest, ServiceCard, UserInterest


def test_profile_private_by_default_and_directory_projection(
    client, db, user, user2, headers, headers2
):
    own = client.get("/api/v1/me", headers=headers).json()
    assert own["is_public"] is False
    assert client.get(f"/api/v1/members/{user.id}", headers=headers2).status_code == 404
    result = client.patch(
        "/api/v1/me",
        headers=headers,
        json={
            "bio": "Hello",
            "study_group": "PRIVATE",
            "is_public": True,
            "interests": [" Python ", "python", "Career"],
            "notifications_enabled": False,
        },
    )
    assert result.status_code == 200
    assert result.json()["interests"] == ["career", "python"]
    assert db.scalars(select(UserInterest).where(UserInterest.user_id == user.id)).all()
    public = client.get(f"/api/v1/members/{user.id}", headers=headers2).json()
    assert public == {
        "photo_url": user.photo_url,
        "id": user.id,
        "first_name": user.first_name,
        "university": user.university,
        "faculty": user.faculty,
        "bio": "Hello",
    }
    assert (
        not {"telegram_id", "username", "interests", "notifications_enabled", "study_group"}
        & public.keys()
    )
    page = client.get("/api/v1/members?limit=1&offset=0", headers=headers2).json()
    assert page["total"] == 1 and len(page["items"]) == 1
    assert (
        client.patch("/api/v1/me", headers=headers, json={"interests": ["python"]}).status_code
        == 200
    )
    assert (
        client.patch("/api/v1/me", headers=headers, json={"interests": []}).json()["interests"]
        == []
    )
    assert client.get("/api/v1/me", headers=headers2).json()["bio"] == user2.bio


def test_profile_rejects_identity_and_null_mutation(client, headers):
    for payload in (
        {"telegram_id": 123},
        {"photo_url": "https://cdn.telegram.org/photo.jpg"},
        {"user_id": 99},
        {"bio": None},
        {"interests": [""]},
        {"interests": ["x" * 51]},
        {"first_name": "   "},
    ):
        assert client.patch("/api/v1/me", headers=headers, json=payload).status_code == 422
    assert client.get("/api/v1/members?limit=101", headers=headers).status_code == 422
    assert client.get("/api/v1/members").status_code in {401, 403}


def test_catalog_labels_and_filters(client, db, headers):
    db.add_all(
        [
            ServiceCard(
                title="Demo service", description="Synthetic card", kind="support", synthetic=True
            ),
            Mentor(
                display_name="Demo mentor",
                bio="Synthetic mentor",
                specialization="Python",
                available=True,
                synthetic=True,
            ),
            Mentor(
                display_name="Unavailable",
                bio="Synthetic mentor",
                specialization="Design",
                available=False,
                synthetic=True,
            ),
        ]
    )
    db.commit()
    result = client.get("/api/v1/services", headers=headers).json()
    assert result["items"][0]["synthetic"] is True
    assert result["items"][0]["url"] is None
    page = client.get(
        "/api/v1/mentors?available=true&specialization=python", headers=headers
    ).json()
    assert page["total"] == 1 and page["items"][0]["synthetic"] is True
    mentor_id = page["items"][0]["id"]
    assert client.get(f"/api/v1/mentors/{mentor_id}", headers=headers).status_code == 200


def test_coordinator_requests_owned_and_cancelled(client, db, user, headers, headers2):
    response = client.post(
        "/api/v1/me/mentor-requests", headers=headers, json={"message": " Find a mentor "}
    )
    assert response.status_code == 201
    request = response.json()
    assert request["mentor_id"] is None and request["message"] == "Find a mentor"
    request_id = request["id"]
    assert db.get(MentorRequest, request_id).user_id == user.id
    assert client.get("/api/v1/me/mentor-requests", headers=headers2).json()["total"] == 0
    path = f"/api/v1/me/mentor-requests/{request_id}"
    assert client.patch(path, headers=headers2, json={"status": "cancelled"}).status_code == 404
    assert client.patch(path, headers=headers, json={"status": "accepted"}).status_code == 422
    assert (
        client.patch(path, headers=headers, json={"status": "cancelled"}).json()["status"]
        == "cancelled"
    )
    assert client.patch(path, headers=headers, json={"status": "cancelled"}).status_code == 200
    assert (
        client.post(
            "/api/v1/me/mentor-requests", headers=headers, json={"message": " ", "mentor_id": None}
        ).status_code
        == 422
    )
    assert (
        client.post(
            "/api/v1/me/mentor-requests",
            headers=headers,
            json={"message": "Help", "user_id": user.id},
        ).status_code
        == 422
    )


def test_unavailable_mentor_and_decided_request(client, db, user, headers):
    mentor = Mentor(display_name="Demo", bio="Synthetic", specialization="Python", available=False)
    db.add(mentor)
    db.commit()
    assert (
        client.post(
            "/api/v1/me/mentor-requests",
            headers=headers,
            json={"message": "Help", "mentor_id": mentor.id},
        ).status_code
        == 409
    )
    request = MentorRequest(user_id=user.id, message="Already decided", status="accepted")
    db.add(request)
    db.commit()
    assert (
        client.patch(
            f"/api/v1/me/mentor-requests/{request.id}",
            headers=headers,
            json={"status": "cancelled"},
        ).status_code
        == 409
    )


def test_organizer_request_decision_authorization_and_state_machine(
    client, db, headers, headers2, admin_headers
):
    request = client.post(
        "/api/v1/me/mentor-requests", headers=headers, json={"message": "Coordinator help"}
    ).json()
    path = f"/api/v1/mentor-requests/{request['id']}"
    for member_headers in (headers, headers2):
        assert (
            client.patch(path, headers=member_headers, json={"status": "accepted"}).status_code
            == 403
        )
    assert (
        client.patch(path, headers=admin_headers, json={"status": "accepted"}).json()["status"]
        == "accepted"
    )
    assert client.patch(path, headers=admin_headers, json={"status": "accepted"}).status_code == 200
    assert client.patch(path, headers=admin_headers, json={"status": "rejected"}).status_code == 409
    second = client.post(
        "/api/v1/me/mentor-requests", headers=headers, json={"message": "Another request"}
    ).json()
    client.patch(
        f"/api/v1/me/mentor-requests/{second['id']}", headers=headers, json={"status": "cancelled"}
    )
    assert (
        client.patch(
            f"/api/v1/mentor-requests/{second['id']}",
            headers=admin_headers,
            json={"status": "accepted"},
        ).status_code
        == 409
    )
    third = client.post(
        "/api/v1/me/mentor-requests", headers=headers, json={"message": "Third request"}
    ).json()
    assert (
        client.patch(
            f"/api/v1/mentor-requests/{third['id']}",
            headers=admin_headers,
            json={"status": "rejected"},
        ).json()["status"]
        == "rejected"
    )


def test_member_search_filters_private_projection_and_literal_wildcards(
    client, db, user, user2, headers, headers2
):
    user.is_public = True
    user.first_name = "Alex"
    user.bio = "Looking for Python team, 100% effort_understood"
    user.interests = [UserInterest(tag="python")]
    user2.bio = "Looking for Python team, 100% effort_understood"
    user2.interests = [UserInterest(tag="python")]
    db.commit()
    for query in (
        "q=alex",
        "q=Looking%20for",
        "interest=PYTHON",
        "university=misis&faculty=it",
        "q=100%25",
        "q=effort_understood",
    ):
        page = client.get("/api/v1/members?" + query, headers=headers2).json()
        assert page["total"] == 1 and page["items"][0]["id"] == user.id
        assert "telegram_id" not in page["items"][0] and "interests" not in page["items"][0]
    assert client.get("/api/v1/members?q=%25_unmatched", headers=headers).json()["total"] == 0
    assert client.get("/api/v1/members?interest=design", headers=headers).json()["total"] == 0
    assert client.get("/api/v1/members?university=Other", headers=headers).json()["total"] == 0
    own = client.get("/api/v1/me", headers=headers).json()
    assert own["telegram_id"] == user.telegram_id and own["username"] == user.username


def test_organizer_queue_filters_and_private_owner_projection(
    client, user, headers, headers2, admin_headers
):
    for member_headers in (headers, headers2):
        assert client.get("/api/v1/mentor-requests", headers=member_headers).status_code == 403
    request = client.post(
        "/api/v1/me/mentor-requests", headers=headers, json={"message": "Need coordinator"}
    ).json()
    assert "user_id" not in request
    page = client.get(
        "/api/v1/mentor-requests?status=submitted&limit=1", headers=admin_headers
    ).json()
    assert page["total"] == 1 and page["items"][0]["user_id"] == user.id
    assert (
        client.get("/api/v1/mentor-requests?status=accepted", headers=admin_headers).json()["total"]
        == 0
    )
    assert (
        client.get("/api/v1/mentor-requests?offset=1", headers=admin_headers).json()["items"] == []
    )
    assert (
        client.get("/api/v1/mentor-requests?status=invalid", headers=admin_headers).status_code
        == 422
    )
