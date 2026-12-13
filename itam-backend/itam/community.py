"""Private profiles, opt-in member directory and coordinator request queue."""

from datetime import datetime
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, ConfigDict, Field, field_validator
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from .auth import current_user, organizer
from .db import get_db
from .models import Mentor, MentorRequest, ServiceCard, User, UserInterest

router = APIRouter(prefix="/api/v1", tags=["community"])


class Page[T](BaseModel):
    items: list[T]
    total: int
    limit: int
    offset: int


class MemberOut(BaseModel):
    photo_url: str | None
    id: int
    first_name: str
    university: str
    faculty: str
    bio: str


class ProfileOut(MemberOut):
    telegram_id: int
    username: str | None
    study_group: str
    is_public: bool
    notifications_enabled: bool
    interests: list[str]


class ProfilePatch(BaseModel):
    model_config = ConfigDict(extra="forbid")
    first_name: str | None = Field(default=None, min_length=1, max_length=100)
    university: str | None = Field(default=None, max_length=200)
    faculty: str | None = Field(default=None, max_length=200)
    study_group: str | None = Field(default=None, max_length=100)
    bio: str | None = Field(default=None, max_length=2000)
    is_public: bool | None = None
    notifications_enabled: bool | None = None
    interests: list[str] | None = Field(default=None, max_length=30)

    @field_validator("*", mode="before")
    @classmethod
    def reject_null(cls, value):
        if value is None:
            raise ValueError("Profile fields cannot be null")
        return value

    @field_validator("first_name", "university", "faculty", "study_group", "bio", mode="before")
    @classmethod
    def trim_text(cls, value):
        return value.strip() if isinstance(value, str) else value

    @field_validator("interests")
    @classmethod
    def normalize_interests(cls, values):
        tags = {value.strip().casefold() for value in values}
        if any(not tag or len(tag) > 50 for tag in tags):
            raise ValueError("Interests must contain between 1 and 50 characters")
        return sorted(tags)


def member_out(user: User) -> MemberOut:
    return MemberOut(
        photo_url=user.photo_url,
        id=user.id,
        first_name=user.first_name,
        university=user.university,
        faculty=user.faculty,
        bio=user.bio,
    )


def profile_out(user: User) -> ProfileOut:
    return ProfileOut(
        **member_out(user).model_dump(),
        telegram_id=user.telegram_id,
        username=user.username,
        study_group=user.study_group,
        is_public=user.is_public,
        notifications_enabled=user.notifications_enabled,
        interests=sorted(interest.tag for interest in user.interests),
    )


@router.get("/me", response_model=ProfileOut)
def get_profile(user: User = Depends(current_user)):
    return profile_out(user)


@router.patch("/me", response_model=ProfileOut)
def update_profile(
    payload: ProfilePatch,
    user: User = Depends(current_user),
    db: Session = Depends(get_db, scope="function"),
):
    changes = payload.model_dump(exclude_unset=True)
    tags = changes.pop("interests", None)
    for key, value in changes.items():
        setattr(user, key, value)
    if tags is not None:
        # Preserve rows for unchanged tags to avoid DELETE/INSERT ordering conflicts.
        existing = {interest.tag: interest for interest in user.interests}
        user.interests = [existing.get(tag) or UserInterest(tag=tag) for tag in tags]
    db.flush()
    return profile_out(user)


@router.get("/members", response_model=Page[MemberOut])
def list_members(
    q: Annotated[
        str | None,
        Query(
            max_length=200,
            description="Literal substring in public name or bio; bio can describe requests",
        ),
    ] = None,
    interest: Annotated[str | None, Query(max_length=50)] = None,
    university: Annotated[str | None, Query(max_length=200)] = None,
    faculty: Annotated[str | None, Query(max_length=200)] = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0,
    user: User = Depends(current_user),
    db: Session = Depends(get_db, scope="function"),
):
    query = select(User).where(User.is_public.is_(True))
    if q:
        escaped = q.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
        query = query.where(
            or_(
                User.first_name.ilike(f"%{escaped}%", escape="\\"),
                User.bio.ilike(f"%{escaped}%", escape="\\"),
            )
        )
    if interest:
        query = query.where(User.interests.any(UserInterest.tag == interest.strip().casefold()))
    if university:
        query = query.where(func.lower(func.trim(User.university)) == university.strip().lower())
    if faculty:
        query = query.where(func.lower(func.trim(User.faculty)) == faculty.strip().lower())
    total = db.scalar(select(func.count()).select_from(query.subquery()))
    rows = db.scalars(query.order_by(User.id).limit(limit).offset(offset)).all()
    return Page(
        items=[member_out(row) for row in rows], total=total or 0, limit=limit, offset=offset
    )


@router.get("/members/{member_id}", response_model=MemberOut)
def get_member(
    member_id: int,
    user: User = Depends(current_user),
    db: Session = Depends(get_db, scope="function"),
):
    row = db.scalar(select(User).where(User.id == member_id, User.is_public.is_(True)))
    if row is None:
        raise HTTPException(404, detail={"code": "member_not_found", "message": "Member not found"})
    return member_out(row)


class ServiceOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    title: str
    description: str
    url: str | None
    kind: str
    synthetic: bool


class MentorOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    display_name: str
    bio: str
    specialization: str
    available: bool
    synthetic: bool


@router.get("/services", response_model=Page[ServiceOut])
def services(
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0,
    user: User = Depends(current_user),
    db: Session = Depends(get_db, scope="function"),
):
    rows = db.scalars(
        select(ServiceCard).order_by(ServiceCard.id).offset(offset).limit(limit)
    ).all()
    return Page(
        items=[ServiceOut.model_validate(row) for row in rows],
        total=db.scalar(select(func.count()).select_from(ServiceCard)) or 0,
        limit=limit,
        offset=offset,
    )


@router.get("/mentors", response_model=Page[MentorOut])
def mentors(
    specialization: Annotated[str | None, Query(max_length=200)] = None,
    available: bool | None = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0,
    user: User = Depends(current_user),
    db: Session = Depends(get_db, scope="function"),
):
    query = select(Mentor)
    if specialization is not None:
        query = query.where(func.lower(Mentor.specialization) == specialization.strip().lower())
    if available is not None:
        query = query.where(Mentor.available == available)
    total = db.scalar(select(func.count()).select_from(query.subquery()))
    rows = db.scalars(query.order_by(Mentor.id).offset(offset).limit(limit)).all()
    return Page(
        items=[MentorOut.model_validate(row) for row in rows],
        total=total or 0,
        limit=limit,
        offset=offset,
    )


@router.get("/mentors/{mentor_id}", response_model=MentorOut)
def mentor(
    mentor_id: int,
    user: User = Depends(current_user),
    db: Session = Depends(get_db, scope="function"),
):
    row = db.get(Mentor, mentor_id)
    if row is None:
        raise HTTPException(404, detail={"code": "mentor_not_found", "message": "Mentor not found"})
    return MentorOut.model_validate(row)


class RequestCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    mentor_id: int | None = Field(default=None, gt=0)
    message: str = Field(min_length=1, max_length=2000)

    @field_validator("message", mode="before")
    @classmethod
    def trim_message(cls, value):
        return value.strip() if isinstance(value, str) else value


class RequestPatch(BaseModel):
    model_config = ConfigDict(extra="forbid")
    status: str = Field(pattern="^cancelled$")


class RequestOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    mentor_id: int | None
    message: str
    status: str
    created_at: datetime


@router.post("/me/mentor-requests", response_model=RequestOut, status_code=201)
def create_request(
    payload: RequestCreate,
    user: User = Depends(current_user),
    db: Session = Depends(get_db, scope="function"),
):
    if payload.mentor_id is not None:
        selected_mentor = db.get(Mentor, payload.mentor_id)
        if selected_mentor is None or not selected_mentor.available:
            raise HTTPException(
                409, detail={"code": "mentor_unavailable", "message": "Mentor is unavailable"}
            )
    row = MentorRequest(user_id=user.id, **payload.model_dump(), status="submitted")
    db.add(row)
    db.flush()
    return RequestOut.model_validate(row)


@router.get("/me/mentor-requests", response_model=Page[RequestOut])
def requests(
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0,
    user: User = Depends(current_user),
    db: Session = Depends(get_db, scope="function"),
):
    query = select(MentorRequest).where(MentorRequest.user_id == user.id)
    total = db.scalar(select(func.count()).select_from(query.subquery()))
    rows = db.scalars(query.order_by(MentorRequest.id.desc()).offset(offset).limit(limit)).all()
    return Page(
        items=[RequestOut.model_validate(row) for row in rows],
        total=total or 0,
        limit=limit,
        offset=offset,
    )


@router.patch("/me/mentor-requests/{request_id}", response_model=RequestOut)
def cancel_request(
    request_id: int,
    payload: RequestPatch,
    user: User = Depends(current_user),
    db: Session = Depends(get_db, scope="function"),
):
    row = db.scalar(
        select(MentorRequest)
        .where(MentorRequest.id == request_id, MentorRequest.user_id == user.id)
        .with_for_update()
    )
    if row is None:
        raise HTTPException(
            404, detail={"code": "request_not_found", "message": "Request not found"}
        )
    if row.status not in {"submitted", "cancelled"}:
        raise HTTPException(
            409,
            detail={"code": "request_decided", "message": "This request has already been decided"},
        )
    row.status = "cancelled"
    db.flush()
    return RequestOut.model_validate(row)


class RequestDecision(BaseModel):
    model_config = ConfigDict(extra="forbid")
    status: Literal["accepted", "rejected"]


@router.patch("/mentor-requests/{request_id}", response_model=RequestOut)
def decide_request(
    request_id: int,
    payload: RequestDecision,
    admin: User = Depends(organizer),
    db: Session = Depends(get_db, scope="function"),
):
    row = db.scalar(select(MentorRequest).where(MentorRequest.id == request_id).with_for_update())
    if row is None:
        raise HTTPException(
            404, detail={"code": "request_not_found", "message": "Request not found"}
        )
    if row.status not in {"submitted", payload.status}:
        raise HTTPException(
            409,
            detail={"code": "request_decided", "message": "This request has already been decided"},
        )
    row.status = payload.status
    db.flush()
    return RequestOut.model_validate(row)


class OrganizerRequestOut(RequestOut):
    user_id: int


@router.get("/mentor-requests", response_model=Page[OrganizerRequestOut])
def organizer_requests(
    status: Literal["submitted", "accepted", "rejected", "cancelled"] | None = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0,
    admin: User = Depends(organizer),
    db: Session = Depends(get_db, scope="function"),
):
    query = select(MentorRequest)
    if status is not None:
        query = query.where(MentorRequest.status == status)
    total = db.scalar(select(func.count()).select_from(query.subquery())) or 0
    rows = db.scalars(query.order_by(MentorRequest.id.desc()).limit(limit).offset(offset)).all()
    return Page(
        items=[OrganizerRequestOut.model_validate(row) for row in rows],
        total=total,
        limit=limit,
        offset=offset,
    )
