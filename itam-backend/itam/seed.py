"""Idempotent synthetic demo scenarios; no authentication tokens or real identities.

Run after migrations with ITAM_ENVIRONMENT=demo or test: python -m itam.seed.
Dates and existing state are preserved on rerun. Explicit --refresh-checkin can
append a current synthetic session while preserving historical sessions.
Negative Telegram IDs cannot pass
TelegramIdentity validation and never grant access to either demo persona.
"""

import argparse
from datetime import UTC, datetime, timedelta

from sqlalchemy import select, text
from sqlalchemy.orm import Session

from itam.config import settings
from itam.db import SessionLocal
from itam.models import (
    Activity,
    ActivitySession,
    ActivityTag,
    Answer,
    Attendance,
    FormQuestion,
    Mentor,
    Plan,
    Registration,
    ServiceCard,
    User,
    UserInterest,
    XPTransaction,
)

ACTIVITIES = (
    ("Открытая встреча сообщества", "event", "open", ("social", "beginner"), 0),
    ("Мастерская Python", "event", "one_click", ("python", "grow", "beginner"), 4),
    ("Командный прототип", "event", "application", ("team", "design"), 6),
    ("Практикум по данным", "course", "application", ("data", "grow"), 8),
    ("Клуб настольных игр", "club", "one_click", ("social", "team"), 3),
    ("Дизайн интерфейсов", "course", "one_click", ("design", "beginner"), 10),
    ("Разговорный клуб", "club", "open", ("social", "explore"), 5),
    ("Демонстрация проектов", "event", "open", ("team", "explore"), -2),
    ("Мастерская идей", "event", "application", ("team", "beginner"), 12),
)


def demo_title(title: str) -> str:
    return f"[ДЕМО] {title}"


def seed(db: Session) -> None:
    if settings.environment not in {"demo", "test"}:
        raise RuntimeError("Synthetic seed is restricted to ITAM_ENVIRONMENT=demo or test")
    db.execute(text("SELECT pg_advisory_xact_lock(734210081)"))
    now = datetime.now(UTC)
    activities: dict[str, Activity] = {}
    for title, kind, participation, tags, days in ACTIVITIES:
        existing = db.scalar(select(Activity).where(Activity.title == demo_title(title)))
        if existing is not None:
            activities[title] = existing
            continue
        start = now + timedelta(days=days, minutes=-15 if days == 0 else 0)
        activity = Activity(
            title=demo_title(title),
            summary="Синтетический пример для демонстрации возможностей.",
            description="Демонстрационная активность. Не является реальным анонсом или записью.",
            kind=kind,
            participation=participation,
            status="published",
            capacity=1 if title == "Мастерская Python" else 20,
            location="Демонстрационная площадка",
            online=False,
            tags=[ActivityTag(tag=tag) for tag in tags],
        )
        activity.sessions = [
            ActivitySession(
                starts_at=start,
                ends_at=start + timedelta(hours=2),
                checkin_opens_at=start - timedelta(minutes=15),
                checkin_closes_at=start + timedelta(hours=2),
            )
        ]
        if kind in {"course", "club"}:
            activity.sessions.append(
                ActivitySession(
                    starts_at=start + timedelta(days=7),
                    ends_at=start + timedelta(days=7, hours=2),
                    checkin_opens_at=start + timedelta(days=7, minutes=-15),
                    checkin_closes_at=start + timedelta(days=7, hours=2),
                )
            )
        if participation == "application":
            activity.questions = [
                FormQuestion(
                    key="motivation",
                    label="Почему вы хотите участвовать?",
                    required=True,
                    max_length=1000,
                )
            ]
        db.add(activity)
        activities[title] = activity
    db.flush()

    personas = {}
    for telegram_id, name in (
        (-1001, "[ДЕМО] Новый участник"),
        (-1002, "[ДЕМО] Активный участник"),
    ):
        persona = db.scalar(select(User).where(User.telegram_id == telegram_id))
        if persona is None:
            persona = User(
                telegram_id=telegram_id,
                first_name=name,
                bio="Синтетический профиль. Вход через Telegram невозможен.",
                is_public=telegram_id == -1002,
            )
            if telegram_id == -1002:
                persona.interests = [UserInterest(tag=tag) for tag in ("python", "team", "design")]
            db.add(persona)
            db.flush()
        personas[telegram_id] = persona
    active = personas[-1002]
    for title, status in (
        ("Мастерская Python", "confirmed"),
        ("Командный прототип", "pending"),
        ("Практикум по данным", "rejected"),
        ("Мастерская идей", "cancelled"),
    ):
        activity = activities[title]
        registration = db.scalar(
            select(Registration).where(
                Registration.user_id == active.id,
                Registration.activity_id == activity.id,
            )
        )
        if registration is not None:
            continue
        registration = Registration(user_id=active.id, activity_id=activity.id, status=status)
        db.add(registration)
        db.flush()
        if activity.questions:
            db.add(
                Answer(
                    registration_id=registration.id,
                    question_id=activity.questions[0].id,
                    value="[ДЕМО] Синтетический ответ участника для показа состояния заявки.",
                )
            )
    planned = activities["Клуб настольных игр"]
    if db.get(Plan, (active.id, planned.id)) is None:
        db.add(Plan(user_id=active.id, activity_id=planned.id))

    historic = activities["Демонстрация проектов"].sessions[0]
    attendance = db.scalar(
        select(Attendance).where(
            Attendance.user_id == active.id,
            Attendance.session_id == historic.id,
        )
    )
    if attendance is None:
        attendance = Attendance(
            user_id=active.id,
            session_id=historic.id,
            created_at=historic.starts_at + timedelta(minutes=5),
        )
        db.add(attendance)
        db.flush()
        db.add(
            XPTransaction(
                user_id=active.id,
                attendance_id=attendance.id,
                amount=10,
                rule_version="participation-v1",
                created_at=attendance.created_at,
            )
        )

    for title, kind in (
        ("Студенческие клубы", "clubs"),
        ("Коворкинги", "coworking"),
        ("База знаний сообщества", "knowledge"),
    ):
        if db.scalar(select(ServiceCard.id).where(ServiceCard.title == demo_title(title))) is None:
            db.add(
                ServiceCard(
                    title=demo_title(title),
                    kind=kind,
                    url=None,
                    synthetic=True,
                    description="Синтетическая справочная карточка; реальная ссылка не подтверждена.",
                )
            )
    for name, specialization, available in (
        ("Демо-наставник А", "python", True),
        ("Демо-наставник Б", "design", False),
        ("Демо-наставник В", "data", True),
    ):
        if db.scalar(select(Mentor.id).where(Mentor.display_name == name)) is None:
            db.add(
                Mentor(
                    display_name=name,
                    specialization=specialization,
                    available=available,
                    synthetic=True,
                    bio="Вымышленный профиль для демонстрации интерфейса.",
                )
            )
    db.flush()


CHECKIN_DEMO_TITLE = demo_title("Открытая встреча сообщества")


def refresh_checkin_session(db: Session, *, now: datetime | None = None) -> ActivitySession:
    """Append a current synthetic session when needed; never move historical dates.

    This is an explicit demo preparation operation, separate from ordinary seed.
    Caller owns the transaction. Existing sessions, attendance, XP, and personas
    stay intact. The activity must already exist and retain its synthetic label.
    """
    if settings.environment not in {"demo", "test"}:
        raise RuntimeError("Synthetic check-in refresh is restricted to demo or test")
    now = now or datetime.now(UTC)
    if now.tzinfo is None or now.utcoffset() is None:
        raise ValueError("Refresh time must be timezone aware")
    db.execute(text("SELECT pg_advisory_xact_lock(734210081)"))
    activity = db.scalar(
        select(Activity).where(Activity.title == CHECKIN_DEMO_TITLE).with_for_update()
    )
    if activity is None:
        raise RuntimeError("Known synthetic check-in activity is missing; run seed first")
    if (
        activity.status != "published"
        or activity.kind != "event"
        or activity.participation != "open"
        or not activity.summary.startswith("Синтетический пример")
        or not activity.description.startswith("Демонстрационная активность.")
    ):
        raise RuntimeError("Check-in refresh requires the unchanged, published synthetic activity")
    existing = db.scalar(
        select(ActivitySession)
        .where(
            ActivitySession.activity_id == activity.id,
            ActivitySession.checkin_opens_at <= now,
            ActivitySession.checkin_closes_at > now,
            ActivitySession.ends_at > now,
        )
        .order_by(ActivitySession.checkin_closes_at.desc(), ActivitySession.id)
    )
    if existing is not None:
        return existing
    session = ActivitySession(
        activity_id=activity.id,
        starts_at=now - timedelta(minutes=5),
        ends_at=now + timedelta(hours=1),
        checkin_opens_at=now - timedelta(minutes=10),
        checkin_closes_at=now + timedelta(hours=1),
    )
    db.add(session)
    db.flush()
    # Expire only this relationship so a caller reading it sees the new session.
    db.expire(activity, ["sessions"])
    return session


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--refresh-checkin",
        action="store_true",
        help="Explicitly append a current synthetic check-in session if none is open (demo/test only)",
    )
    args = parser.parse_args(argv)
    refreshed_message = None
    with SessionLocal.begin() as db:
        seed(db)
        if args.refresh_checkin:
            session = refresh_checkin_session(db)
            refreshed_message = (
                f"Synthetic check-in session {session.id} is ready until "
                f"{session.checkin_closes_at.isoformat()}; historical sessions were preserved."
            )
    if refreshed_message:
        print(refreshed_message)
    print("Synthetic demo scenarios are ready; no authentication tokens were created.")


if __name__ == "__main__":
    main()
