from datetime import UTC, datetime, timedelta

import pytest
from pydantic import ValidationError
from sqlalchemy import func, select

from itam.auth import TelegramIdentity
from itam.config import settings
from itam.models import (
    Activity,
    ActivitySession,
    Answer,
    Attendance,
    AuthSession,
    CheckinToken,
    Mentor,
    Plan,
    Registration,
    ServiceCard,
    User,
    XPTransaction,
)
from itam.seed import CHECKIN_DEMO_TITLE, demo_title, refresh_checkin_session, seed


def count(db, model):
    return db.scalar(select(func.count()).select_from(model))


def test_seed_scenarios_are_idempotent_and_preserve_existing_state(db):
    real = User(telegram_id=55123, first_name="Existing member", bio="Keep this profile")
    db.add(real)
    seed(db)
    db.flush()
    models = (
        Activity,
        User,
        Registration,
        Answer,
        Attendance,
        XPTransaction,
        Plan,
        Mentor,
        ServiceCard,
    )
    initial = {model.__name__: count(db, model) for model in models}
    # Verify scenario coverage while allowing unrelated, preexisting content.
    assert initial["Activity"] >= 9 and initial["User"] >= 3
    assert initial["Registration"] >= 4 and initial["Answer"] >= 3
    assert initial["Attendance"] >= 1 and initial["XPTransaction"] >= 1
    assert initial["Plan"] >= 1 and initial["Mentor"] >= 3 and initial["ServiceCard"] >= 3
    active = db.scalar(select(User).where(User.telegram_id == -1002))
    newcomer = db.scalar(select(User).where(User.telegram_id == -1001))
    assert active is not None and newcomer is not None
    assert active.first_name == "Активный участник" and active.is_public
    assert not newcomer.is_public and not newcomer.interests
    assert count(db, AuthSession) == 0 and count(db, CheckinToken) == 0
    assert set(db.scalars(select(Registration.status)).all()) == {
        "confirmed",
        "pending",
        "rejected",
        "cancelled",
    }
    full = db.scalar(select(Activity).where(Activity.title == demo_title("Встреча Хакатон-клуба")))
    assert full is not None and full.capacity == 1
    assert (
        db.scalar(
            select(func.count())
            .select_from(Registration)
            .where(
                Registration.activity_id == full.id,
                Registration.status.in_(["confirmed", "pending"]),
            )
        )
        == 1
    )
    now = datetime.now(UTC)
    current = db.scalar(
        select(Activity).where(Activity.title == demo_title("Клубные дни ITAM (Открытая встреча)"))
    )
    completed = db.scalar(
        select(Activity).where(Activity.title == demo_title("Погружение ITAM: демо проектов"))
    )
    assert current is not None and completed is not None
    assert current.sessions[0].checkin_opens_at <= now < current.sessions[0].checkin_closes_at
    assert completed.sessions[0].ends_at < now
    award = db.scalar(select(XPTransaction))
    attendance = db.scalar(select(Attendance))
    assert award is not None and attendance is not None
    assert award.attendance_id == attendance.id and award.amount == 10
    assert award.user_id == attendance.user_id == active.id
    assert set(db.scalars(select(Mentor.available)).all()) == {True, False}
    assert set(db.scalars(select(ServiceCard.kind)).all()) == {"clubs", "coworking", "knowledge"}
    assert all(card.url and not card.synthetic for card in db.scalars(select(ServiceCard)).all())
    original_dates = [
        session.starts_at
        for activity in db.scalars(select(Activity).order_by(Activity.id)).all()
        for session in activity.sessions
    ]
    pending = db.scalar(select(Registration).where(Registration.status == "pending"))
    pending.status = "rejected"
    answer = db.scalar(select(Answer).where(Answer.registration_id == pending.id))
    answer.value = "Edited answer is preserved"
    db.flush()
    seed(db)
    db.flush()
    assert {model.__name__: count(db, model) for model in models} == initial
    assert pending.status == "rejected" and answer.value == "Edited answer is preserved"
    assert [
        session.starts_at
        for activity in db.scalars(select(Activity).order_by(Activity.id)).all()
        for session in activity.sessions
    ] == original_dates
    assert real.first_name == "Existing member" and real.bio == "Keep this profile"
    with pytest.raises(ValidationError):
        TelegramIdentity(id=-1002, first_name="Synthetic")


def test_seed_rejects_production_before_any_write(db, monkeypatch):
    monkeypatch.setattr(settings, "environment", "production")
    with pytest.raises(RuntimeError, match="restricted"):
        seed(db)
    assert count(db, Activity) == 0 and count(db, User) == 0


def test_refresh_after_elapsed_time_appends_session_preserving_history_and_personas(db):
    seed(db)
    activity = db.scalar(select(Activity).where(Activity.title == CHECKIN_DEMO_TITLE))
    assert activity is not None
    old_sessions = {
        session.id: (
            session.starts_at,
            session.ends_at,
            session.checkin_opens_at,
            session.checkin_closes_at,
        )
        for session in db.scalars(select(ActivitySession)).all()
    }
    history = [
        (row.id, row.user_id, row.session_id, row.created_at)
        for row in db.scalars(select(Attendance)).all()
    ]
    awards = [
        (row.id, row.user_id, row.attendance_id, row.amount, row.created_at)
        for row in db.scalars(select(XPTransaction)).all()
    ]
    personas = [
        (row.id, row.first_name, row.bio, row.is_public) for row in db.scalars(select(User)).all()
    ]
    # Advance the scenario clock beyond every existing demo session window.
    later = max(
        session.checkin_closes_at for session in db.scalars(select(ActivitySession)).all()
    ) + timedelta(days=1)
    fresh = refresh_checkin_session(db, now=later)
    assert fresh.id not in old_sessions
    assert fresh.activity_id == activity.id
    assert fresh.checkin_opens_at <= later < fresh.checkin_closes_at
    assert fresh.starts_at <= later < fresh.ends_at
    assert len(activity.sessions) == 2
    assert refresh_checkin_session(db, now=later + timedelta(minutes=10)).id == fresh.id
    seed(db)
    assert count(db, ActivitySession) == len(old_sessions) + 1
    assert {
        session.id: (
            session.starts_at,
            session.ends_at,
            session.checkin_opens_at,
            session.checkin_closes_at,
        )
        for session in db.scalars(
            select(ActivitySession).where(ActivitySession.id.in_(old_sessions))
        ).all()
    } == old_sessions
    assert [
        (row.id, row.user_id, row.session_id, row.created_at)
        for row in db.scalars(select(Attendance)).all()
    ] == history
    assert [
        (row.id, row.user_id, row.attendance_id, row.amount, row.created_at)
        for row in db.scalars(select(XPTransaction)).all()
    ] == awards
    assert [
        (row.id, row.first_name, row.bio, row.is_public) for row in db.scalars(select(User)).all()
    ] == personas
    assert count(db, AuthSession) == 0 and count(db, CheckinToken) == 0


def test_refresh_reuses_open_session_without_refreshing_dates(db):
    seed(db)
    now = datetime.now(UTC)
    original = db.scalar(select(Activity).where(Activity.title == CHECKIN_DEMO_TITLE)).sessions[0]
    dates = (
        original.starts_at,
        original.ends_at,
        original.checkin_opens_at,
        original.checkin_closes_at,
    )
    before = count(db, ActivitySession)
    assert refresh_checkin_session(db, now=now).id == original.id
    assert refresh_checkin_session(db, now=now + timedelta(minutes=1)).id == original.id
    assert count(db, ActivitySession) == before
    assert (
        original.starts_at,
        original.ends_at,
        original.checkin_opens_at,
        original.checkin_closes_at,
    ) == dates


def test_default_seed_does_not_refresh_expired_checkin(db):
    seed(db)
    current = db.scalar(select(Activity).where(Activity.title == CHECKIN_DEMO_TITLE))
    old = current.sessions[0]
    old.starts_at -= timedelta(days=10)
    old.ends_at -= timedelta(days=10)
    old.checkin_opens_at -= timedelta(days=10)
    old.checkin_closes_at -= timedelta(days=10)
    db.flush()
    old_window = (old.starts_at, old.ends_at, old.checkin_opens_at, old.checkin_closes_at)
    count_before = count(db, ActivitySession)
    seed(db)
    assert count(db, ActivitySession) == count_before
    assert (old.starts_at, old.ends_at, old.checkin_opens_at, old.checkin_closes_at) == old_window
    assert old.checkin_closes_at < datetime.now(UTC)


def test_refresh_rejects_production_and_altered_activity(db, monkeypatch):
    seed(db)
    count_before = count(db, ActivitySession)
    monkeypatch.setattr(settings, "environment", "production")
    with pytest.raises(RuntimeError, match="restricted"):
        refresh_checkin_session(db)
    assert count(db, ActivitySession) == count_before
    monkeypatch.setattr(settings, "environment", "test")
    activity = db.scalar(select(Activity).where(Activity.title == CHECKIN_DEMO_TITLE))
    activity.status = "cancelled"
    db.flush()
    with pytest.raises(RuntimeError, match="unchanged, published synthetic"):
        refresh_checkin_session(db)
    assert activity.status == "cancelled"
    assert count(db, ActivitySession) == count_before
    activity.status = "published"
    activity.summary = "Unrelated content with a colliding label"
    db.flush()
    with pytest.raises(RuntimeError, match="unchanged, published synthetic"):
        refresh_checkin_session(db)
    assert count(db, ActivitySession) == count_before


def test_seed_preserves_unrelated_services_and_personas(db):
    service = ServiceCard(
        title="Existing fixture service",
        kind="external",
        url="https://service.example.invalid",
        description="Existing test fixture; no real service asserted.",
        synthetic=False,
    )
    user = User(telegram_id=543219, first_name="Existing fixture", bio="Preserve me")
    db.add_all([service, user])
    db.flush()
    seed(db)
    refresh_checkin_session(db)
    assert service.url == "https://service.example.invalid" and service.synthetic is False
    assert user.first_name == "Existing fixture" and user.bio == "Preserve me"
