import hashlib
import hmac
import json
from datetime import timedelta
from urllib.parse import urlencode

import pytest
from sqlalchemy import func, select

from itam.auth import hash_token, utcnow
from itam.config import Settings, settings
from itam.models import AuthSession, User


def signed_init(*, timestamp=None, user=None, extra=None):
    values = {
        "auth_date": str(timestamp or int(utcnow().timestamp())),
        "user": json.dumps(user or {"id": 12345678, "first_name": "Test"}),
    }
    values.update(extra or {})
    check = "\n".join(f"{key}={value}" for key, value in sorted(values.items()))
    secret = hmac.new(
        b"WebAppData", settings.bot_token.get_secret_value().encode(), hashlib.sha256
    ).digest()
    values["hash"] = hmac.new(secret, check.encode(), hashlib.sha256).hexdigest()
    return urlencode(values)


def test_signature_login_replay_canonical_logout(client, db):
    raw = signed_init(extra={"signature": "test-telegram-extra-field"})
    result = client.post("/api/v1/auth/telegram", json={"init_data": raw})
    assert result.status_code == 200, result.text
    token = result.json()["access_token"]
    assert result.headers["cache-control"] == "no-store"
    session = db.get(AuthSession, hash_token(token))
    assert session is not None and session.token_hash != token
    headers = {"Authorization": f"Bearer {token}"}
    assert client.get("/api/v1/me", headers=headers).json()["telegram_id"] == 12345678
    assert client.post("/api/v1/auth/telegram", json={"init_data": raw}).status_code == 409
    reordered = "&".join(reversed(raw.split("&")))
    assert client.post("/api/v1/auth/telegram", json={"init_data": reordered}).status_code == 409
    assert client.delete("/api/v1/auth/session", headers=headers).status_code == 204
    assert client.get("/api/v1/me", headers=headers).status_code == 401
    assert db.scalar(select(func.count()).select_from(User)) == 1


@pytest.mark.parametrize("raw", ["garbage", "hash=nope", "auth_date=0&user={}&hash=" + "0" * 64])
def test_bad_signature(client, raw):
    response = client.post("/api/v1/auth/telegram", json={"init_data": raw})
    assert response.status_code == 401
    assert response.json()["error"]["code"] == "invalid_init_data"


def test_expired_future_duplicate_and_identity_validation(client):
    invalid = [
        signed_init(timestamp=int((utcnow() - timedelta(hours=1)).timestamp())),
        signed_init(timestamp=int((utcnow() + timedelta(hours=1)).timestamp())),
        signed_init() + "&user=forged",
        signed_init(user={"id": True, "first_name": "Test"}),
        signed_init(user={"id": -1, "first_name": "Test"}),
        signed_init(user={"id": 5, "first_name": ""}),
    ]
    for raw in invalid:
        assert client.post("/api/v1/auth/telegram", json={"init_data": raw}).status_code == 401


def test_expired_session_and_admin_denied(client, db, headers):
    assert (
        client.post(
            "/api/v1/activities",
            headers=headers,
            json={
                "title": "No permission",
                "kind": "event",
                "participation": "open",
            },
        ).status_code
        == 403
    )
    token = headers["Authorization"].removeprefix("Bearer ")
    session = db.get(AuthSession, hash_token(token))
    session.expires_at = utcnow() - timedelta(seconds=1)
    db.commit()
    response = client.get("/api/v1/me", headers=headers)
    assert response.status_code == 401
    assert response.headers["www-authenticate"] == "Bearer"


def test_rate_limit_commits_failed_attempts(client, monkeypatch):
    monkeypatch.setattr(settings, "auth_requests_per_minute", 2)
    for _ in range(2):
        assert (
            client.post("/api/v1/auth/telegram", json={"init_data": "invalid"}).status_code == 401
        )
    result = client.post("/api/v1/auth/telegram", json={"init_data": "invalid"})
    assert result.status_code == 429
    assert result.headers["retry-after"] == "60"


def test_production_no_auth_backdoor():
    with pytest.raises(ValueError):
        Settings(environment="production", bot_token="", _env_file=None)
    with pytest.raises(ValueError):
        Settings(environment="demo", database_url="sqlite://", _env_file=None)


def test_boundary_health_readiness_and_openapi(client):
    assert client.get("/health").status_code == 200
    assert client.get("/ready").status_code == 200
    response = client.post("/api/v1/auth/telegram", content=b"x" * 65537)
    assert response.status_code == 413
    schema = client.get("/openapi.json").json()
    assert "/api/v1/checkins" in schema["paths"]
    assert "/api/v1/activities" in schema["paths"]
    assert "/api/v1/me" in schema["paths"]


def test_unknown_route_errors_are_structured(client):
    response = client.get("/api/v1/nonexistent")
    assert response.status_code == 404
    assert response.json()["error"]["code"] == "http_error"


def test_readiness_handles_unmigrated_database(client, monkeypatch):
    from sqlalchemy.exc import ProgrammingError

    import itam.main

    class MissingSchema:
        def __enter__(self):
            return self

        def __exit__(self, *args):
            pass

        def execute(self, *args):
            return None

        def scalars(self, *args):
            raise ProgrammingError("SELECT version_num", {}, Exception("table missing"))

    monkeypatch.setattr(itam.main, "SessionLocal", MissingSchema)
    response = client.get("/ready")
    assert response.status_code == 503
    assert response.json()["error"]["code"] == "schema_not_ready"
    assert "table missing" not in response.text


def test_readiness_rejects_stale_unknown_or_empty_revisions(client, db):
    from pathlib import Path

    from alembic.script import ScriptDirectory
    from sqlalchemy import text

    expected = ScriptDirectory(str(Path(__file__).parents[1] / "migrations")).get_heads()
    assert client.get("/ready").status_code == 200
    try:
        for revision in ("outdated_revision", "0001_initial", None):
            db.execute(text("DELETE FROM alembic_version"))
            if revision:
                db.execute(
                    text("INSERT INTO alembic_version (version_num) VALUES (:revision)"),
                    {"revision": revision},
                )
            db.commit()
            if revision in expected:
                continue
            assert client.get("/ready").status_code == 503
    finally:
        db.execute(text("DELETE FROM alembic_version"))
        for head in expected:
            db.execute(
                text("INSERT INTO alembic_version (version_num) VALUES (:revision)"),
                {"revision": head},
            )
        db.commit()
    assert client.get("/ready").status_code == 200
