"""Real PostgreSQL integration fixtures. The database must be disposable *_test."""

import os
import secrets
from datetime import timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.engine import make_url

os.environ.setdefault("ITAM_ENVIRONMENT", "test")
os.environ.setdefault("ITAM_BOT_TOKEN", "test-only-token")
os.environ.setdefault("ITAM_ADMIN_TELEGRAM_IDS", "[900001]")

from itam.auth import hash_token, utcnow  # noqa: E402
from itam.config import settings  # noqa: E402
from itam.db import Base, SessionLocal, engine  # noqa: E402
from itam.main import app  # noqa: E402
from itam.models import AuthSession, User  # noqa: E402


@pytest.fixture(autouse=True)
def isolated_database():
    url = make_url(settings.database_url)
    if settings.environment != "test" or not (url.database or "").endswith("_test"):
        pytest.fail("Tests require ITAM_ENVIRONMENT=test and a disposable database ending _test")
    names = ", ".join(f'"{table.name}"' for table in Base.metadata.sorted_tables)
    with engine.begin() as conn:
        conn.execute(text(f"TRUNCATE TABLE {names} RESTART IDENTITY CASCADE"))
    yield
    with engine.begin() as conn:
        conn.execute(text(f"TRUNCATE TABLE {names} RESTART IDENTITY CASCADE"))


@pytest.fixture
def db():
    with SessionLocal() as session:
        yield session
        session.rollback()


@pytest.fixture
def client():
    with TestClient(app) as test_client:
        yield test_client


def create_user(db, telegram_id, name):
    user = User(telegram_id=telegram_id, first_name=name, university="MISIS", faculty="IT")
    db.add(user)
    db.commit()
    return user


@pytest.fixture
def user(db):
    return create_user(db, 100001, "Demo member")


@pytest.fixture
def user2(db):
    return create_user(db, 100002, "Second demo member")


@pytest.fixture
def admin(db):
    return create_user(db, 900001, "Demo organizer")


def session_headers(db, user):
    token = secrets.token_urlsafe(32)
    db.add(
        AuthSession(
            token_hash=hash_token(token), user_id=user.id, expires_at=utcnow() + timedelta(hours=1)
        )
    )
    db.commit()
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture
def headers(db, user):
    return session_headers(db, user)


@pytest.fixture
def headers2(db, user2):
    return session_headers(db, user2)


@pytest.fixture
def admin_headers(db, admin):
    return session_headers(db, admin)
