"""Published catalog and organizer activity management."""

from datetime import datetime
from typing import Literal, Never

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, ConfigDict, Field, model_validator
from sqlalchemy import exists, func, or_, select
from sqlalchemy.orm import Session, selectinload

from .auth import current_user, organizer, utcnow
from .db import get_db
from .models import Activity, ActivitySession, ActivityTag, FormQuestion, Plan, Registration, User

router = APIRouter()


def fail(status: int, code: str, message: str) -> Never:
    raise HTTPException(status, detail={"code": code, "message": message})


def eligible(activity: Activity, user: User) -> bool:
    def normalize(value):
        return (value or "").strip().casefold()

    return all(
        not normalize(expected) or normalize(expected) == normalize(actual)
        for expected, actual in (
            (activity.university, user.university),
            (activity.faculty, user.faculty),
        )
    )


class SessionIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    starts_at: datetime
    ends_at: datetime
    checkin_opens_at: datetime
    checkin_closes_at: datetime

    @model_validator(mode="after")
    def valid_window(self):
        values = (self.starts_at, self.ends_at, self.checkin_opens_at, self.checkin_closes_at)
        if any(v.tzinfo is None or v.utcoffset() is None for v in values):
            raise ValueError("All timestamps must include a timezone")
        if not (
            self.starts_at < self.ends_at
            and self.checkin_opens_at < self.checkin_closes_at
            and self.checkin_opens_at < self.ends_at
            and self.checkin_closes_at > self.starts_at
        ):
            raise ValueError("Session and check-in windows must be ordered and overlap")
        return self


class SessionOut(SessionIn):
    model_config = ConfigDict(from_attributes=True)
    id: int
    activity_id: int


class QuestionIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    key: str = Field(min_length=1, max_length=100, pattern=r"^[A-Za-z0-9_-]+$")
    label: str = Field(min_length=1, max_length=500)
    required: bool = False
    max_length: int = Field(default=2000, ge=1, le=2000)


class QuestionOut(QuestionIn):
    model_config = ConfigDict(from_attributes=True)
    id: int


class ActivityIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    title: str = Field(min_length=1, max_length=200)
    summary: str = Field(default="", max_length=1000)
    description: str = Field(default="", max_length=20000)
    kind: Literal["event", "course", "club"]
    participation: Literal["open", "one_click", "application"]
    status: Literal["draft", "published"] = "draft"
    capacity: int | None = Field(default=None, gt=0)
    cover_url: str | None = Field(default=None, max_length=2000)
    location: str = Field(default="", max_length=500)
    online: bool = False
    university: str | None = Field(default=None, max_length=200)
    faculty: str | None = Field(default=None, max_length=200)
    tags: list[str] = Field(default_factory=list, max_length=30)
    questions: list[QuestionIn] = Field(default_factory=list, max_length=30)
    sessions: list[SessionIn] = Field(default_factory=list, max_length=100)

    @model_validator(mode="after")
    def unique_fields(self):
        if len({q.key for q in self.questions}) != len(self.questions):
            raise ValueError("Question keys must be unique")
        if any(not t.strip() or len(t) > 50 for t in self.tags):
            raise ValueError("Tags must contain 1–50 characters")
        if self.questions and self.participation != "application":
            raise ValueError("Questions require application participation")
        return self


class ActivityPatch(BaseModel):
    model_config = ConfigDict(extra="forbid")
    status: Literal["draft", "published", "cancelled"] | None = None
    capacity: int | None = Field(default=None, gt=0)

    @model_validator(mode="after")
    def valid_status(self):
        if "status" in self.model_fields_set and self.status is None:
            raise ValueError("Status cannot be null")
        return self


class ActivityOut(BaseModel):
    id: int
    title: str
    summary: str
    description: str
    kind: str
    participation: str
    status: str
    capacity: int | None
    cover_url: str | None
    location: str
    online: bool
    university: str | None
    faculty: str | None
    created_at: datetime
    tags: list[str]
    sessions: list[SessionOut]
    questions: list[QuestionOut]
    planned: bool = False
    registration_status: str | None = None
    spots_remaining: int | None = None


class ActivityPage(BaseModel):
    items: list[ActivityOut]
    total: int
    limit: int
    offset: int


ACTIVITY_LOAD = (
    selectinload(Activity.tags),
    selectinload(Activity.sessions),
    selectinload(Activity.questions),
)


def occupied_counts(db: Session, ids: list[int]) -> dict[int, int]:
    if not ids:
        return {}
    return {
        key: count
        for key, count in db.execute(
            select(Registration.activity_id, func.count())
            .where(
                Registration.activity_id.in_(ids), Registration.status.in_(["pending", "confirmed"])
            )
            .group_by(Registration.activity_id)
        ).all()
    }


def serialize_activity(
    activity: Activity, *, planned=False, registration_status=None, occupied=0
) -> dict:
    fields = (
        "id",
        "title",
        "summary",
        "description",
        "kind",
        "participation",
        "status",
        "capacity",
        "cover_url",
        "location",
        "online",
        "university",
        "faculty",
        "created_at",
    )
    return {
        **{k: getattr(activity, k) for k in fields},
        "tags": sorted(t.tag for t in activity.tags),
        "sessions": sorted(activity.sessions, key=lambda s: (s.starts_at, s.id)),
        "questions": sorted(activity.questions, key=lambda q: q.id),
        "planned": planned,
        "registration_status": registration_status,
        "spots_remaining": None
        if activity.capacity is None
        else max(0, activity.capacity - occupied),
    }


def activity_results(db: Session, activities: list[Activity], user: User) -> list[dict]:
    ids = [a.id for a in activities]
    counts = occupied_counts(db, ids)
    plans = (
        set(
            db.scalars(
                select(Plan.activity_id).where(Plan.user_id == user.id, Plan.activity_id.in_(ids))
            ).all()
        )
        if ids
        else set()
    )
    registrations: dict[int, str] = (
        {
            key: status
            for key, status in db.execute(
                select(Registration.activity_id, Registration.status).where(
                    Registration.user_id == user.id, Registration.activity_id.in_(ids)
                )
            ).all()
        }
        if ids
        else {}
    )
    return [
        serialize_activity(
            a,
            planned=a.id in plans,
            registration_status=registrations.get(a.id),
            occupied=counts.get(a.id, 0),
        )
        for a in activities
    ]


@router.get("/activities", response_model=ActivityPage)
def catalog(
    q: str | None = Query(default=None, max_length=200),
    kind: Literal["event", "course", "club"] | None = None,
    participation: Literal["open", "one_click", "application"] | None = None,
    tag: str | None = Query(default=None, max_length=50),
    university: str | None = Query(default=None, max_length=300),
    faculty: str | None = Query(default=None, max_length=300),
    available_only: bool = False,
    planned_only: bool = False,
    sort: Literal["upcoming", "newest"] = "upcoming",
    limit: int = Query(20, ge=1, le=100),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db, scope="function"),
    user: User = Depends(current_user),
):
    query = select(Activity).where(Activity.status == "published")
    if q:
        escaped = q.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
        query = query.where(
            or_(
                Activity.title.ilike(f"%{escaped}%", escape="\\"),
                Activity.summary.ilike(f"%{escaped}%", escape="\\"),
                Activity.description.ilike(f"%{escaped}%", escape="\\"),
            )
        )
    if kind:
        query = query.where(Activity.kind == kind)
    if participation:
        query = query.where(Activity.participation == participation)
    if tag:
        query = query.where(Activity.tags.any(ActivityTag.tag == tag))
    if planned_only:
        query = query.where(
            exists(
                select(Plan.user_id).where(Plan.activity_id == Activity.id, Plan.user_id == user.id)
            )
        )
    if available_only:
        count = (
            select(func.count(Registration.id))
            .where(
                Registration.activity_id == Activity.id,
                Registration.status.in_(["pending", "confirmed"]),
            )
            .correlate(Activity)
            .scalar_subquery()
        )
        query = query.where(
            or_(Activity.capacity.is_(None), count < Activity.capacity),
            Activity.sessions.any(ActivitySession.ends_at > utcnow()),
        )
    if available_only or university is not None or faculty is not None:
        # Python casefold preserves Unicode normalization consistently with mutations.
        # Apply matching IDs before count/pagination; relationship loading stays batched.
        restrictions = db.execute(
            select(Activity.id, Activity.university, Activity.faculty).where(
                Activity.id.in_(query.with_only_columns(Activity.id))
            )
        ).all()
        allowed = []
        for activity_id, activity_university, activity_faculty in restrictions:
            pairs = ((activity_university, university), (activity_faculty, faculty))
            if any(
                requested is not None
                and (actual or "").strip().casefold() != requested.strip().casefold()
                for actual, requested in pairs
            ):
                continue
            if available_only and any(
                expected and expected.strip().casefold() != actual.strip().casefold()
                for expected, actual in (
                    (activity_university, user.university),
                    (activity_faculty, user.faculty),
                )
                if expected and expected.strip()
            ):
                continue
            allowed.append(activity_id)
        query = query.where(Activity.id.in_(allowed))
    total = db.scalar(select(func.count()).select_from(query.subquery()))
    next_session = (
        select(func.min(ActivitySession.starts_at))
        .where(ActivitySession.activity_id == Activity.id, ActivitySession.ends_at > utcnow())
        .correlate(Activity)
        .scalar_subquery()
    )
    query = (
        query.order_by(Activity.created_at.desc(), Activity.id.desc())
        if sort == "newest"
        else query.order_by(next_session.asc().nulls_last(), Activity.id.asc())
    )
    rows = list(db.scalars(query.options(*ACTIVITY_LOAD).limit(limit).offset(offset)).all())
    return {
        "items": activity_results(db, rows, user),
        "total": total,
        "limit": limit,
        "offset": offset,
    }


@router.get("/activities/{activity_id}", response_model=ActivityOut)
def detail(
    activity_id: int,
    db: Session = Depends(get_db, scope="function"),
    user: User = Depends(current_user),
):
    activity = db.scalar(
        select(Activity)
        .where(Activity.id == activity_id, Activity.status == "published")
        .options(*ACTIVITY_LOAD)
    )
    if not activity:
        fail(404, "activity_not_found", "Activity not found")
    return activity_results(db, [activity], user)[0]


@router.post("/activities", response_model=ActivityOut, status_code=201)
def create_activity(
    body: ActivityIn,
    db: Session = Depends(get_db, scope="function"),
    user: User = Depends(organizer),
):
    activity = Activity(**body.model_dump(exclude={"tags", "questions", "sessions"}))
    activity.tags = [ActivityTag(tag=t) for t in sorted(set(body.tags))]
    activity.questions = [FormQuestion(**q.model_dump()) for q in body.questions]
    activity.sessions = [ActivitySession(**s.model_dump()) for s in body.sessions]
    db.add(activity)
    db.flush()
    return serialize_activity(activity)


@router.patch("/activities/{activity_id}", response_model=ActivityOut)
def update_activity(
    activity_id: int,
    body: ActivityPatch,
    db: Session = Depends(get_db, scope="function"),
    user: User = Depends(organizer),
):
    activity = db.scalar(
        select(Activity).where(Activity.id == activity_id).with_for_update().options(*ACTIVITY_LOAD)
    )
    if activity is None:
        fail(404, "activity_not_found", "Activity not found")
    occupied = occupied_counts(db, [activity_id]).get(activity_id, 0)
    if "capacity" in body.model_fields_set:
        if body.capacity is not None and body.capacity < occupied:
            fail(409, "capacity_below_enrollment", "Capacity cannot be below current reservations")
        activity.capacity = body.capacity
    if "status" in body.model_fields_set:
        assert body.status is not None
        activity.status = body.status
    db.flush()
    return serialize_activity(activity, occupied=occupied)


@router.post("/activities/{activity_id}/sessions", response_model=SessionOut, status_code=201)
def create_session(
    activity_id: int,
    body: SessionIn,
    db: Session = Depends(get_db, scope="function"),
    user: User = Depends(organizer),
):
    activity = db.scalar(select(Activity).where(Activity.id == activity_id).with_for_update())
    if not activity:
        fail(404, "activity_not_found", "Activity not found")
    if activity.status == "cancelled":
        fail(409, "activity_cancelled", "Activity is cancelled")
    session = ActivitySession(activity_id=activity_id, **body.model_dump())
    db.add(session)
    db.flush()
    return session
