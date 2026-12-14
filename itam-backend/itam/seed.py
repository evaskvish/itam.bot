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
    ("Клубные дни ITAM (Открытая встреча)", "event", "open", ("social", "beginner"), 0),
    ("Встреча Хакатон-клуба", "event", "one_click", ("python", "grow", "beginner"), 4),
    ("Вайбатон ITAM", "event", "application", ("team", "design"), 6),
    ("Курс AI Knowledge Club: ML & DL", "course", "application", ("data", "grow"), 8),
    ("GameDev клуб ITAM", "club", "one_click", ("social", "team"), 3),
    ("Курс по продуктовому дизайну", "course", "one_click", ("design", "beginner"), 10),
    ("CTF клуб ITAM", "club", "open", ("social", "explore"), 5),
    ("Погружение ITAM: демо проектов", "event", "open", ("team", "explore"), -2),
    ("ACM клуб: разбор алгоритмов", "event", "application", ("team", "beginner"), 12),
)

CHECKIN_DEMO_SUMMARY = "Знакомство с клубами и возможностями IT at MISIS."
CHECKIN_DEMO_DESCRIPTION = "Открытая встреча сообщества ITAM. Подготовленный сценарий для показа записи и чекина."


def demo_title(title: str) -> str:
    return title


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
        faculty = (
            "ИКН"
            if title == "Курс по продуктовому дизайну"
            else ("ИНМ" if title == "CTF клуб ITAM" else None)
        )
        activity = Activity(
            title=demo_title(title),
            summary=CHECKIN_DEMO_SUMMARY,
            description=CHECKIN_DEMO_DESCRIPTION,
            kind=kind,
            participation=participation,
            status="published",
            capacity=1 if title == "Встреча Хакатон-клуба" else 20,
            location="Коворкинг ITAM (НИТУ МИСИС)",
            online=False,
            university="НИТУ МИСИС" if faculty else None,
            faculty=faculty,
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
        (-1001, "Новый участник"),
        (-1002, "Активный участник"),
    ):
        persona = db.scalar(select(User).where(User.telegram_id == telegram_id))
        if persona is None:
            persona = User(
                telegram_id=telegram_id,
                first_name=name,
                bio="Подготовленный профиль участника (вход через Telegram отключён).",
                is_public=telegram_id == -1002,
            )
            if telegram_id == -1002:
                persona.interests = [UserInterest(tag=tag) for tag in ("python", "team", "design")]
            db.add(persona)
            db.flush()
        personas[telegram_id] = persona
    active = personas[-1002]
    for title, status in (
        ("Встреча Хакатон-клуба", "confirmed"),
        ("Вайбатон ITAM", "pending"),
        ("Курс AI Knowledge Club: ML & DL", "rejected"),
        ("ACM клуб: разбор алгоритмов", "cancelled"),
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
                    value="Хочу участвовать и развиваться в клубах ITAM.",
                )
            )
    planned = activities["GameDev клуб ITAM"]
    if db.get(Plan, (active.id, planned.id)) is None:
        db.add(Plan(user_id=active.id, activity_id=planned.id))

    historic = activities["Погружение ITAM: демо проектов"].sessions[0]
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

    for title, kind, url, description in (
        (
            "Клубы и направления ITAM",
            "clubs",
            "https://itatmisis.ru",
            "Хакатон-клуб, Дизайн-клуб, AI Knowledge Club, GameDev, ACM, CTF и РобоЛаба на itatmisis.ru.",
        ),
        (
            "Telegram-канал ITAM MISIS",
            "coworking",
            "https://t.me/itatmisis",
            "Официальные анонсы, запуски курсов и события сообщества (@itatmisis).",
        ),
        (
            "Портал и бот ITAM",
            "knowledge",
            "https://info.itatmisis.ru",
            "База знаний, программа менторства ITAM.Alumni и бот @itatmisis_bot.",
        ),
    ):
        if db.scalar(select(ServiceCard.id).where(ServiceCard.title == demo_title(title))) is None:
            db.add(
                ServiceCard(
                    title=demo_title(title),
                    kind=kind,
                    url=url,
                    synthetic=False,
                    description=description,
                )
            )
    for name, specialization, available in (
        ("Наставник ITAM.Alumni (Python)", "python", True),
        ("Наставник ITAM.Alumni (Дизайн)", "design", False),
        ("Наставник ITAM.Alumni (ML/Data)", "data", True),
    ):
        if db.scalar(select(Mentor.id).where(Mentor.display_name == name)) is None:
            db.add(
                Mentor(
                    display_name=name,
                    specialization=specialization,
                    available=available,
                    synthetic=True,
                    bio="Профиль программы менторства ITAM.Alumni (подготовленные данные для показа).",
                )
            )
    db.flush()


CHECKIN_DEMO_TITLE = demo_title("Клубные дни ITAM (Открытая встреча)")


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
        or activity.summary != CHECKIN_DEMO_SUMMARY
        or activity.description != CHECKIN_DEMO_DESCRIPTION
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
