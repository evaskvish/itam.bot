"""Plans, registration, and transactional attendance awards."""

import secrets
from datetime import datetime, timedelta
from typing import Literal

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import delete, func, or_, select
from sqlalchemy.orm import Session

from .activities import ACTIVITY_LOAD, ActivityOut, activity_results, eligible, fail
from .auth import current_user, hash_token, organizer, rate_limit_request, utcnow
from .config import settings
from .db import get_db
from .models import (
    Activity,
    ActivitySession,
    Answer,
    Attendance,
    CheckinToken,
    FormQuestion,
    Plan,
    Registration,
    User,
    XPTransaction,
)

router = APIRouter()


class Ok(BaseModel):
    ok: bool = True


class RegistrationIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    answers: dict[str, str] = Field(default_factory=dict, max_length=30)


class RegistrationOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    user_id: int
    activity_id: int
    status: str
    created_at: datetime
    answers: dict[str, str] = Field(default_factory=dict)


class RegistrationPage(BaseModel):
    items: list[RegistrationOut]
    total: int
    limit: int
    offset: int


class RegistrationDecision(BaseModel):
    model_config = ConfigDict(extra="forbid")
    status: Literal["confirmed", "rejected"]


class PlanItem(BaseModel):
    activity: ActivityOut
    planned: bool
    registration_status: str | None


class PlanPage(BaseModel):
    items: list[PlanItem]
    total: int
    limit: int
    offset: int


class ScheduleItem(PlanItem):
    session_id: int
    starts_at: datetime
    ends_at: datetime


class SchedulePage(BaseModel):
    items: list[ScheduleItem]
    total: int
    limit: int
    offset: int


class TokenIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    ttl_seconds: int = Field(default=300, ge=1, le=300)


class TokenOut(BaseModel):
    token: str
    expires_at: datetime
    session_id: int


class CheckinIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    token: str = Field(min_length=32, max_length=512)


class AttendanceOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    user_id: int
    session_id: int
    created_at: datetime
    xp_awarded: int = 10


class AttendancePage(BaseModel):
    items: list[AttendanceOut]
    total: int
    limit: int
    offset: int


class PassportOut(BaseModel):
    xp: int
    attendance_count: int
    rule_version: str = "participation-v1"
    meaning: str = "XP records participation only; it does not certify skills."


def locked_activity(
    db: Session, activity_id: int, user: User | None = None, published: bool = True
):
    activity = db.scalar(
        select(Activity).where(Activity.id == activity_id).with_for_update().options(*ACTIVITY_LOAD)
    )
    if activity is None or (published and activity.status != "published"):
        fail(404, "activity_not_found", "Activity not found")
    if user is not None and not eligible(activity, user):
        fail(403, "ineligible", "Your university or faculty does not meet activity eligibility")
    return activity


def registration_for(db: Session, activity_id: int, user_id: int):
    return db.scalar(
        select(Registration).where(
            Registration.activity_id == activity_id, Registration.user_id == user_id
        )
    )


def assert_capacity(db: Session, activity: Activity):
    occupied = db.scalar(
        select(func.count())
        .select_from(Registration)
        .where(
            Registration.activity_id == activity.id,
            Registration.status.in_(["pending", "confirmed"]),
        )
    )
    if activity.capacity is not None and (occupied or 0) >= activity.capacity:
        fail(409, "activity_full", "Activity is full")


def answer_maps(db: Session, ids: list[int]) -> dict[int, dict[str, str]]:
    result: dict[int, dict[str, str]] = {key: {} for key in ids}
    if ids:
        for registration_id, key, value in db.execute(
            select(Answer.registration_id, FormQuestion.key, Answer.value)
            .join(FormQuestion, FormQuestion.id == Answer.question_id)
            .where(Answer.registration_id.in_(ids))
        ):
            result[registration_id][key] = value
    return result


def registration_output(db: Session, registration: Registration) -> dict:
    return {
        **{
            key: getattr(registration, key)
            for key in ("id", "user_id", "activity_id", "status", "created_at")
        },
        "answers": answer_maps(db, [registration.id])[registration.id],
    }


def validate_answers(activity: Activity, answers: dict[str, str]):
    questions = {q.key: q for q in activity.questions}
    if set(answers) - questions.keys():
        fail(422, "unknown_answer", "Answers contain unknown question keys")
    for key, question in questions.items():
        value = answers.get(key, "")
        if question.required and not value.strip():
            fail(422, "required_answer", "A required answer is missing")
        if len(value) > question.max_length:
            fail(422, "answer_too_long", "An answer exceeds its maximum length")
    return questions


@router.put("/me/plans/{activity_id}", response_model=Ok)
def add_plan(
    activity_id: int,
    db: Session = Depends(get_db, scope="function"),
    user: User = Depends(current_user),
):
    locked_activity(db, activity_id, user)
    if db.get(Plan, (user.id, activity_id)) is None:
        db.add(Plan(user_id=user.id, activity_id=activity_id))
        db.flush()
    return Ok()


@router.delete("/me/plans/{activity_id}", response_model=Ok)
def remove_plan(
    activity_id: int,
    db: Session = Depends(get_db, scope="function"),
    user: User = Depends(current_user),
):
    locked_activity(db, activity_id, published=False)
    db.execute(delete(Plan).where(Plan.user_id == user.id, Plan.activity_id == activity_id))
    return Ok()


def planned_query(user: User):
    return select(Activity).where(
        Activity.status != "draft",
        or_(
            Activity.id.in_(select(Plan.activity_id).where(Plan.user_id == user.id)),
            Activity.id.in_(
                select(Registration.activity_id).where(Registration.user_id == user.id)
            ),
        ),
    )


@router.get("/me/plans", response_model=PlanPage)
def plans(
    limit: int = Query(20, ge=1, le=100),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db, scope="function"),
    user: User = Depends(current_user),
):
    query = planned_query(user)
    total = db.scalar(select(func.count()).select_from(query.subquery()))
    rows = list(
        db.scalars(
            query.order_by(Activity.id).options(*ACTIVITY_LOAD).limit(limit).offset(offset)
        ).all()
    )
    items = activity_results(db, rows, user)
    return {
        "items": [
            {
                "activity": a,
                "planned": a["planned"],
                "registration_status": a["registration_status"],
            }
            for a in items
        ],
        "total": total,
        "limit": limit,
        "offset": offset,
    }


@router.get("/me/schedule", response_model=SchedulePage)
def schedule(
    from_: datetime = Query(alias="from"),
    to: datetime = Query(),
    limit: int = Query(20, ge=1, le=100),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db, scope="function"),
    user: User = Depends(current_user),
):
    if from_.tzinfo is None or to.tzinfo is None or from_ >= to:
        fail(422, "invalid_range", "Provide an ordered range with timezone-aware timestamps")
    query = select(ActivitySession).where(
        ActivitySession.activity_id.in_(planned_query(user).with_only_columns(Activity.id)),
        ActivitySession.starts_at < to,
        ActivitySession.ends_at > from_,
    )
    total = db.scalar(select(func.count()).select_from(query.subquery()))
    sessions = list(
        db.scalars(
            query.order_by(ActivitySession.starts_at, ActivitySession.id)
            .limit(limit)
            .offset(offset)
        ).all()
    )
    ids = list({s.activity_id for s in sessions})
    activities = (
        list(db.scalars(select(Activity).where(Activity.id.in_(ids)).options(*ACTIVITY_LOAD)).all())
        if ids
        else []
    )
    mapped = {a["id"]: a for a in activity_results(db, activities, user)}
    return {
        "items": [
            {
                "activity": mapped[s.activity_id],
                "planned": mapped[s.activity_id]["planned"],
                "registration_status": mapped[s.activity_id]["registration_status"],
                "session_id": s.id,
                "starts_at": s.starts_at,
                "ends_at": s.ends_at,
            }
            for s in sessions
        ],
        "total": total,
        "limit": limit,
        "offset": offset,
    }


@router.put("/activities/{activity_id}/registration", response_model=RegistrationOut)
def register(
    activity_id: int,
    body: RegistrationIn,
    db: Session = Depends(get_db, scope="function"),
    user: User = Depends(current_user),
):
    activity = locked_activity(db, activity_id, user)
    if not any(s.ends_at > utcnow() for s in activity.sessions):
        fail(409, "activity_completed", "Activity has no remaining sessions")
    if activity.participation == "open":
        fail(409, "registration_not_required", "Open activities do not require registration")
    questions = validate_answers(activity, body.answers)
    registration = registration_for(db, activity_id, user.id)
    if registration and registration.status in ("pending", "confirmed"):
        return registration_output(db, registration)
    assert_capacity(db, activity)
    status = "pending" if activity.participation == "application" else "confirmed"
    if registration:
        registration.status = status
        db.execute(delete(Answer).where(Answer.registration_id == registration.id))
    else:
        registration = Registration(user_id=user.id, activity_id=activity_id, status=status)
        db.add(registration)
        db.flush()
    for key, value in body.answers.items():
        db.add(Answer(registration_id=registration.id, question_id=questions[key].id, value=value))
    db.flush()
    return registration_output(db, registration)


@router.patch("/activities/{activity_id}/registration", response_model=RegistrationOut)
def edit_application(
    activity_id: int,
    body: RegistrationIn,
    db: Session = Depends(get_db, scope="function"),
    user: User = Depends(current_user),
):
    activity = locked_activity(db, activity_id, user)
    registration = registration_for(db, activity_id, user.id)
    if registration is None:
        fail(404, "registration_not_found", "Registration not found")
    if registration.status != "pending":
        fail(409, "application_not_editable", "Only pending applications can be edited")
    if not any(session.ends_at > utcnow() for session in activity.sessions):
        fail(409, "activity_completed", "Activity has no remaining sessions")
    questions = validate_answers(activity, body.answers)
    db.execute(delete(Answer).where(Answer.registration_id == registration.id))
    for key, value in body.answers.items():
        db.add(Answer(registration_id=registration.id, question_id=questions[key].id, value=value))
    db.flush()
    return registration_output(db, registration)


@router.delete("/activities/{activity_id}/registration", response_model=Ok)
def cancel_registration(
    activity_id: int,
    db: Session = Depends(get_db, scope="function"),
    user: User = Depends(current_user),
):
    locked_activity(db, activity_id, published=False)
    registration = registration_for(db, activity_id, user.id)
    if registration and registration.status in ("pending", "confirmed"):
        registration.status = "cancelled"
        db.flush()
    return Ok()


@router.get("/me/registrations", response_model=RegistrationPage)
def registrations(
    limit: int = Query(20, ge=1, le=100),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db, scope="function"),
    user: User = Depends(current_user),
):
    query = select(Registration).where(Registration.user_id == user.id)
    rows = list(
        db.scalars(
            query.order_by(Registration.created_at.desc(), Registration.id.desc())
            .limit(limit)
            .offset(offset)
        ).all()
    )
    answers = answer_maps(db, [registration.id for registration in rows])
    return {
        "items": [
            {
                **{
                    key: getattr(registration, key)
                    for key in ("id", "user_id", "activity_id", "status", "created_at")
                },
                "answers": answers[registration.id],
            }
            for registration in rows
        ],
        "total": db.scalar(select(func.count()).select_from(query.subquery())),
        "limit": limit,
        "offset": offset,
    }


@router.get("/activities/{activity_id}/registrations", response_model=RegistrationPage)
def organizer_registration_queue(
    activity_id: int,
    status: Literal["pending", "confirmed", "cancelled", "rejected"] | None = None,
    limit: int = Query(20, ge=1, le=100),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db, scope="function"),
    user: User = Depends(organizer),
):
    if db.get(Activity, activity_id) is None:
        fail(404, "activity_not_found", "Activity not found")
    query = select(Registration).where(Registration.activity_id == activity_id)
    if status:
        query = query.where(Registration.status == status)
    rows = list(
        db.scalars(
            query.order_by(Registration.created_at, Registration.id).limit(limit).offset(offset)
        ).all()
    )
    answers = answer_maps(db, [registration.id for registration in rows])
    return {
        "items": [
            {
                **{
                    key: getattr(registration, key)
                    for key in ("id", "user_id", "activity_id", "status", "created_at")
                },
                "answers": answers[registration.id],
            }
            for registration in rows
        ],
        "total": db.scalar(select(func.count()).select_from(query.subquery())),
        "limit": limit,
        "offset": offset,
    }


@router.patch("/registrations/{registration_id}", response_model=RegistrationOut)
def decide_registration(
    registration_id: int,
    body: RegistrationDecision,
    db: Session = Depends(get_db, scope="function"),
    user: User = Depends(organizer),
):
    activity_id = db.scalar(
        select(Registration.activity_id).where(Registration.id == registration_id)
    )
    if activity_id is None:
        fail(404, "registration_not_found", "Registration not found")
    locked_activity(db, activity_id)
    registration = db.get(Registration, registration_id, populate_existing=True)
    if registration is None:
        fail(404, "registration_not_found", "Registration not found")
    if registration.status == body.status:
        return registration_output(db, registration)
    if registration.status != "pending":
        fail(409, "invalid_transition", "Only pending applications can be decided")
    registration.status = body.status
    db.flush()
    return registration_output(db, registration)


@router.post("/sessions/{session_id}/checkin-tokens", response_model=TokenOut, status_code=201)
def issue_token(
    session_id: int,
    body: TokenIn,
    db: Session = Depends(get_db, scope="function"),
    user: User = Depends(organizer),
):
    rate_limit_request(str(user.id), "checkin_token_issue", settings.checkin_requests_per_minute)
    activity_id = db.scalar(
        select(ActivitySession.activity_id).where(ActivitySession.id == session_id)
    )
    if activity_id is None:
        fail(404, "session_not_found", "Session not found")
    activity = locked_activity(db, activity_id)
    session = next(s for s in activity.sessions if s.id == session_id)
    now = utcnow()
    if not session.checkin_opens_at <= now < session.checkin_closes_at:
        fail(409, "checkin_closed", "Check-in window is closed")
    active = db.scalar(
        select(func.count())
        .select_from(CheckinToken)
        .where(CheckinToken.session_id == session_id, CheckinToken.expires_at > now)
    )
    if (active or 0) >= 10:
        fail(429, "token_limit", "This session already has ten active tokens")
    token = secrets.token_urlsafe(32)
    expires = min(now + timedelta(seconds=body.ttl_seconds), session.checkin_closes_at)
    db.add(
        CheckinToken(
            session_id=session_id,
            token_hash=hash_token(token),
            expires_at=expires,
            created_by=user.id,
        )
    )
    db.flush()
    return {"token": token, "expires_at": expires, "session_id": session_id}


@router.post("/checkins", response_model=AttendanceOut)
def checkin(
    body: CheckinIn,
    db: Session = Depends(get_db, scope="function"),
    user: User = Depends(current_user),
):
    rate_limit_request(str(user.id), "checkin", settings.checkin_requests_per_minute)
    record = db.scalar(
        select(CheckinToken).where(CheckinToken.token_hash == hash_token(body.token))
    )
    if record is None:
        fail(404, "invalid_token", "Check-in token not found")
    activity_id = db.scalar(
        select(ActivitySession.activity_id).where(ActivitySession.id == record.session_id)
    )
    if activity_id is None:
        fail(404, "session_not_found", "Session not found")
    activity = locked_activity(db, activity_id, user)
    session = next(s for s in activity.sessions if s.id == record.session_id)
    existing = db.scalar(
        select(Attendance).where(Attendance.user_id == user.id, Attendance.session_id == session.id)
    )
    # A retry returns the original award even when the original token has since expired.
    if existing:
        return existing
    now = utcnow()
    if record.expires_at <= now:
        fail(410, "expired_token", "Check-in token expired")
    if not session.checkin_opens_at <= now < session.checkin_closes_at:
        fail(409, "checkin_closed", "Check-in window is closed")
    if activity.participation != "open":
        registration = registration_for(db, activity.id, user.id)
        if registration is None or registration.status != "confirmed":
            fail(403, "registration_required", "Confirmed registration is required")
    attendance = Attendance(user_id=user.id, session_id=session.id)
    db.add(attendance)
    db.flush()
    db.add(
        XPTransaction(
            user_id=user.id, attendance_id=attendance.id, amount=10, rule_version="participation-v1"
        )
    )
    db.flush()
    return attendance


@router.get("/me/attendance", response_model=AttendancePage)
def attendance(
    limit: int = Query(20, ge=1, le=100),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db, scope="function"),
    user: User = Depends(current_user),
):
    query = select(Attendance).where(Attendance.user_id == user.id)
    return {
        "items": db.scalars(
            query.order_by(Attendance.created_at.desc(), Attendance.id.desc())
            .limit(limit)
            .offset(offset)
        ).all(),
        "total": db.scalar(select(func.count()).select_from(query.subquery())),
        "limit": limit,
        "offset": offset,
    }


@router.get("/me/passport", response_model=PassportOut)
def passport(db: Session = Depends(get_db, scope="function"), user: User = Depends(current_user)):
    return PassportOut(
        xp=db.scalar(
            select(func.coalesce(func.sum(XPTransaction.amount), 0)).where(
                XPTransaction.user_id == user.id
            )
        )
        or 0,
        attendance_count=db.scalar(
            select(func.count()).select_from(Attendance).where(Attendance.user_id == user.id)
        )
        or 0,
    )
