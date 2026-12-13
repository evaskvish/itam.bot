"""Profile photos come only from the verified Telegram identity, never client profile input."""

import hashlib
import hmac
import json
from urllib.parse import parse_qsl, urlencode

import pytest
from sqlalchemy import select

from itam.auth import utcnow
from itam.config import settings
from itam.models import User


def signed_identity(user, nonce):
    fields = {
        "auth_date": str(int(utcnow().timestamp())),
        "query_id": nonce,
        "user": json.dumps(user),
    }
    check = "\n".join(f"{key}={value}" for key, value in sorted(fields.items()))
    secret = hmac.new(
        b"WebAppData", settings.bot_token.get_secret_value().encode(), hashlib.sha256
    ).digest()
    fields["hash"] = hmac.new(secret, check.encode(), hashlib.sha256).hexdigest()
    return urlencode(fields)


def test_verified_photo_persistence_visibility_upsert_and_removal(client, db, headers2):
    identity = {
        "id": 1122334455,
        "first_name": "Photo demo",
        "photo_url": "https://cdn.telegram.org/photos/first.jpg",
    }
    login = client.post(
        "/api/v1/auth/telegram", json={"init_data": signed_identity(identity, "photo-first")}
    )
    assert login.status_code == 200
    headers = {"Authorization": f"Bearer {login.json()['access_token']}"}
    own = client.get("/api/v1/me", headers=headers).json()
    assert own["photo_url"] == identity["photo_url"]
    assert client.get(f"/api/v1/members/{own['id']}", headers=headers2).status_code == 404
    client.patch("/api/v1/me", headers=headers, json={"is_public": True})
    public = client.get(f"/api/v1/members/{own['id']}", headers=headers2).json()
    assert public["photo_url"] == identity["photo_url"]
    assert "telegram_id" not in public and "username" not in public
    assert (
        client.get("/api/v1/members?q=Photo", headers=headers2).json()["items"][0]["photo_url"]
        == identity["photo_url"]
    )
    assert (
        client.patch(
            "/api/v1/me", headers=headers, json={"photo_url": "https://attacker.invalid/photo.png"}
        ).status_code
        == 422
    )
    identity["photo_url"] = "https://cdn.telegram.org/photos/updated.jpg"
    assert (
        client.post(
            "/api/v1/auth/telegram", json={"init_data": signed_identity(identity, "photo-updated")}
        ).status_code
        == 200
    )
    db.expire_all()
    stored = db.scalar(select(User).where(User.telegram_id == identity["id"]))
    assert stored.photo_url == identity["photo_url"]
    del identity["photo_url"]
    assert (
        client.post(
            "/api/v1/auth/telegram", json={"init_data": signed_identity(identity, "photo-removed")}
        ).status_code
        == 200
    )
    assert client.get("/api/v1/me", headers=headers).json()["photo_url"] is None
    assert client.get(f"/api/v1/members/{own['id']}", headers=headers2).json()["photo_url"] is None


@pytest.mark.parametrize(
    "photo",
    [
        "javascript:alert(1)",
        "http://cdn.telegram.org/photo.jpg",
        "https://user:password@cdn.telegram.org/photo.jpg",
        "//cdn.telegram.org/photo.jpg",
        "https:///photo.jpg",
        "",
        "https://cdn.telegram.org/has space.jpg",
        "https://cdn.telegram.org/\nphoto.jpg",
        "https://cdn.telegram.org/\\photo.jpg",
        "https://cdn.telegram.org/" + "a" * 2048,
        123,
    ],
)
def test_invalid_signed_photo_is_rejected(client, photo):
    identity = {"id": 1122334455, "first_name": "Photo demo", "photo_url": photo}
    response = client.post(
        "/api/v1/auth/telegram", json={"init_data": signed_identity(identity, "invalid-photo")}
    )
    assert response.status_code == 401
    assert response.json()["error"]["code"] == "invalid_init_data"


def test_tampered_photo_is_not_accepted_without_valid_signature(client):
    raw = signed_identity(
        {
            "id": 1122334455,
            "first_name": "Photo demo",
            "photo_url": "https://cdn.telegram.org/original.jpg",
        },
        "tampered-photo",
    )
    fields = dict(parse_qsl(raw))
    identity = json.loads(fields["user"])
    identity["photo_url"] = "https://attacker.invalid/changed.jpg"
    fields["user"] = json.dumps(identity)
    response = client.post("/api/v1/auth/telegram", json={"init_data": urlencode(fields)})
    assert response.status_code == 401


def test_photo_cannot_be_supplied_outside_signed_identity(client, headers):
    raw = signed_identity({"id": 1122334455, "first_name": "Photo demo"}, "outer-photo")
    assert (
        client.post(
            "/api/v1/auth/telegram",
            json={"init_data": raw, "photo_url": "https://cdn.telegram.org/photo.jpg"},
        ).status_code
        == 422
    )
    assert client.patch("/api/v1/me", headers=headers, json={"photo_url": None}).status_code == 422
