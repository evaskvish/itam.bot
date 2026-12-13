from datetime import timedelta

from sqlalchemy import select

from itam.auth import utcnow
from itam.models import Activity, ActivitySession, ActivityTag, Reaction, Registration, UserInterest


def make_activity(db, title, *, tags=(), future=True, **kwargs):
    start = utcnow() + timedelta(days=2 if future else -2)
    activity = Activity(
        title=title, kind="event", participation="one_click", status="published", **kwargs
    )
    activity.tags = [ActivityTag(tag=tag) for tag in tags]
    activity.sessions = [
        ActivitySession(
            starts_at=start,
            ends_at=start + timedelta(hours=2),
            checkin_opens_at=start - timedelta(minutes=10),
            checkin_closes_at=start + timedelta(hours=1),
        )
    ]
    db.add(activity)
    db.commit()
    return activity


def test_cold_start_deterministic_pagination_and_random(client, db, headers):
    first = make_activity(db, "First")
    second = make_activity(db, "Second")
    result = client.get("/api/v1/recommendations?limit=1", headers=headers)
    assert result.status_code == 200
    page = result.json()
    assert page["total"] == 2 and page["items"][0]["activity"]["id"] == first.id
    assert page["items"][0]["cold_start"] is True
    assert page["items"][0]["reasons"] == ["Upcoming activity to explore"]
    assert (
        client.get("/api/v1/recommendations?offset=1", headers=headers).json()["items"][0][
            "activity"
        ]["id"]
        == second.id
    )
    path = "/api/v1/recommendations/random?seed=42"
    assert client.get(path, headers=headers).json() == client.get(path, headers=headers).json()
    assert client.get("/api/v1/recommendations?intent=unknown", headers=headers).status_code == 422


def test_tag_score_reasons_and_intent(client, db, user, headers):
    db.add(UserInterest(user_id=user.id, tag="python"))
    db.commit()
    db.expire(user, ["interests"])
    unmatched = make_activity(db, "Unmatched")
    python = make_activity(db, "Python", tags=["python"])
    beginner = make_activity(db, "Python intro", tags=["python", "beginner"])
    result = client.get("/api/v1/recommendations?intent=beginner", headers=headers).json()["items"]
    assert [item["activity"]["id"] for item in result] == [beginner.id, python.id, unmatched.id]
    assert result[0]["score"] == 5
    assert result[0]["cold_start"] is False
    assert "Matches your interests: python" in result[0]["reasons"]
    assert "Matches your beginner intent: beginner" in result[0]["reasons"]


def test_eligibility_filters_full_pending_completed_disliked_and_private(
    client, db, user, user2, headers
):
    good = make_activity(db, "Eligible")
    make_activity(db, "Completed", future=False)
    make_activity(db, "Restricted", university="Unrelated university")
    make_activity(db, "Faculty restricted", faculty="Unrelated faculty")
    full = make_activity(db, "Pending takes space", capacity=1)
    db.add(Registration(user_id=user2.id, activity_id=full.id, status="pending"))
    disliked = make_activity(db, "Disliked")
    db.add(Reaction(user_id=user.id, activity_id=disliked.id, value="dislike"))
    draft = make_activity(db, "Draft")
    draft.status = "draft"
    cancelled = make_activity(db, "Cancelled")
    cancelled.status = "cancelled"
    no_sessions = Activity(
        title="No sessions", kind="club", participation="open", status="published"
    )
    db.add(no_sessions)
    db.commit()
    page = client.get("/api/v1/recommendations", headers=headers).json()
    assert [item["activity"]["id"] for item in page["items"]] == [good.id]
    assert (
        client.get("/api/v1/recommendations/random?seed=2", headers=headers).json()["activity"][
            "id"
        ]
        == good.id
    )
    good.status = "cancelled"
    db.commit()
    assert client.get("/api/v1/recommendations/random", headers=headers).json() is None


def test_reactions_owned_upsert_and_affect_recommendations(
    client, db, user, user2, headers, headers2
):
    liked = make_activity(db, "Liked", tags=["python"])
    peer = make_activity(db, "Related", tags=["python"])
    path = f"/api/v1/activities/{liked.id}/reaction"
    assert (
        client.put(path, headers=headers, json={"value": "like", "user_id": user2.id}).status_code
        == 422
    )
    assert client.put(path, headers=headers, json={"value": "like"}).status_code == 200
    assert client.put(path, headers=headers, json={"value": "like"}).status_code == 200
    assert db.get(Reaction, (user.id, liked.id)).value == "like"
    assert db.get(Reaction, (user2.id, liked.id)) is None
    result = client.get("/api/v1/recommendations", headers=headers).json()["items"]
    related = next(item for item in result if item["activity"]["id"] == peer.id)
    assert related["score"] == 1 and related["cold_start"] is False
    assert "Shares tags with activities you liked: python" in related["reasons"]
    assert client.put(path, headers=headers2, json={"value": "dislike"}).status_code == 200
    assert client.delete(path, headers=headers).status_code == 204
    assert db.get(Reaction, (user2.id, liked.id)).value == "dislike"
    assert db.scalar(select(Reaction).where(Reaction.user_id == user.id)) is None


def test_unicode_tags_scores_and_pagination_preserve_distinct_normalized_tags(
    client, db, user, headers
):
    db.add(UserInterest(user_id=user.id, tag="strasse"))
    db.commit()
    low = make_activity(db, "Unmatched")
    high = make_activity(db, "Unicode match", tags=["Straße", "STRASSE"])
    response = client.get("/api/v1/recommendations?limit=1", headers=headers).json()
    assert response["total"] == 2
    item = response["items"][0]
    assert item["activity"]["id"] == high.id and item["score"] == 3
    assert item["reasons"] == ["Matches your interests: strasse"]
    second = client.get("/api/v1/recommendations?limit=1&offset=1", headers=headers).json()
    assert second["items"][0]["activity"]["id"] == low.id
