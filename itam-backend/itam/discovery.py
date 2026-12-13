"""Deterministic tag matching; reasons describe signals, never predicted outcomes."""

import random
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from pydantic import BaseModel, ConfigDict
from sqlalchemy import case, delete, exists, func, literal, or_, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session
from sqlalchemy.sql.elements import ColumnElement

from .activities import ACTIVITY_LOAD, ActivityOut, activity_results, eligible
from .auth import current_user, utcnow
from .community import Page
from .db import get_db
from .models import Activity, ActivitySession, ActivityTag, Reaction, Registration, User

router = APIRouter(prefix="/api/v1", tags=["discovery"])
Intent = Literal["grow", "team", "social", "beginner", "explore"]
INTENT_TAGS = {
    "grow": {"grow", "career", "skills", "learning"},
    "team": {"team", "project", "hackathon", "teamwork"},
    "social": {"social", "community", "networking"},
    "beginner": {"beginner", "intro", "introduction"},
    "explore": {"explore", "discovery"},
}


class RecommendationOut(BaseModel):
    activity: ActivityOut
    score: int
    reasons: list[str]
    cold_start: bool


class ReactionIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    value: Literal["like", "dislike"]


class ReactionOut(BaseModel):
    activity_id: int
    value: Literal["like", "dislike"]


def ranked_query(db: Session, user: User, intent: Intent | None):
    """Project tags/restrictions; filter, rank and paginate IDs in PostgreSQL."""
    interests = {item.tag.casefold().strip() for item in user.interests}
    liked_tags = {
        tag.strip().casefold()
        for tag in db.scalars(
            select(ActivityTag.tag)
            .join(Activity, Activity.id == ActivityTag.activity_id)
            .join(Reaction, Reaction.activity_id == Activity.id)
            .where(
                Activity.status == "published",
                Reaction.user_id == user.id,
                Reaction.value == "like",
            )
            .distinct()
        )
    }
    targets = interests | liked_tags | INTENT_TAGS.get(intent or "", set())
    # Python casefold deliberately matches eligibility and reason generation for Unicode.
    # Read distinct tag names only; never hydrate off-page activities or relationships.
    raw_tags: dict[str, list[str]] = {}
    if targets:
        for raw in db.scalars(select(ActivityTag.tag).distinct()):
            normalized = raw.strip().casefold()
            if normalized in targets:
                raw_tags.setdefault(normalized, []).append(raw)
    score: ColumnElement[int] = literal(0)
    for tag, raw_values in sorted(raw_tags.items()):
        weight = (3 if tag in interests else 0) + (1 if tag in liked_tags else 0)
        weight += 2 if tag in INTENT_TAGS.get(intent or "", set()) else 0
        score = score + case((Activity.tags.any(ActivityTag.tag.in_(raw_values)), weight), else_=0)
    next_start = (
        select(func.min(ActivitySession.starts_at))
        .where(ActivitySession.activity_id == Activity.id, ActivitySession.starts_at > utcnow())
        .correlate(Activity)
        .scalar_subquery()
    )
    occupied = (
        select(func.count(Registration.id))
        .where(
            Registration.activity_id == Activity.id,
            Registration.status.in_(["pending", "confirmed"]),
        )
        .correlate(Activity)
        .scalar_subquery()
    )
    disliked = exists(
        select(Reaction.user_id).where(
            Reaction.activity_id == Activity.id,
            Reaction.user_id == user.id,
            Reaction.value == "dislike",
        )
    )
    query = select(Activity.id, score.label("score"), next_start.label("next_start")).where(
        Activity.status == "published",
        next_start.is_not(None),
        ~disliked,
        or_(Activity.capacity.is_(None), occupied < Activity.capacity),
    )
    restrictions = db.execute(
        select(Activity.id, Activity.university, Activity.faculty).where(
            Activity.status == "published",
            or_(Activity.university.is_not(None), Activity.faculty.is_not(None)),
        )
    )
    excluded = [
        activity_id
        for activity_id, university, faculty in restrictions
        if any(
            (expected or "").strip().casefold() not in {"", actual.strip().casefold()}
            for expected, actual in ((university, user.university), (faculty, user.faculty))
        )
    ]
    if excluded:
        query = query.where(Activity.id.not_in(excluded))
    return query.order_by(score.desc(), next_start, Activity.id), interests, liked_tags


def hydrate_recommendations(db: Session, user: User, selected, interests, liked_tags, intent):
    if not selected:
        return []
    ids = [row.id for row in selected]
    by_id = {
        row.id: row
        for row in db.scalars(select(Activity).where(Activity.id.in_(ids)).options(*ACTIVITY_LOAD))
    }
    ordered = [by_id[activity_id] for activity_id in ids]
    serialized = activity_results(db, ordered, user)
    cold_start = not interests and not liked_tags
    result = []
    for row, activity, model in zip(selected, ordered, serialized, strict=True):
        tags = {tag.tag.strip().casefold() for tag in activity.tags}
        matching, liked = sorted(tags & interests), sorted(tags & liked_tags)
        intent_matches = sorted(tags & INTENT_TAGS.get(intent or "", set()))
        reasons = []
        if matching:
            reasons.append("Matches your interests: " + ", ".join(matching))
        if liked:
            reasons.append("Shares tags with activities you liked: " + ", ".join(liked))
        if intent_matches:
            reasons.append(f"Matches your {intent} intent: " + ", ".join(intent_matches))
        if not reasons:
            reasons.append(
                "Upcoming activity to explore"
                if cold_start
                else "Upcoming activity outside your matched tags"
            )
        result.append(
            RecommendationOut(
                activity=ActivityOut.model_validate(model),
                score=row.score,
                reasons=reasons,
                cold_start=cold_start,
            )
        )
    return result


@router.get("/recommendations", response_model=Page[RecommendationOut])
def recommendations(
    intent: Intent | None = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0,
    user: User = Depends(current_user),
    db: Session = Depends(get_db, scope="function"),
):
    query, interests, liked_tags = ranked_query(db, user, intent)
    total = db.scalar(select(func.count()).select_from(query.order_by(None).subquery())) or 0
    selected = db.execute(query.limit(limit).offset(offset)).all()
    return Page(
        items=hydrate_recommendations(db, user, selected, interests, liked_tags, intent),
        total=total,
        limit=limit,
        offset=offset,
    )


@router.get("/recommendations/random", response_model=RecommendationOut | None)
def random_recommendation(
    intent: Intent | None = None,
    seed: Annotated[int | None, Query(ge=0, le=2**63 - 1)] = None,
    user: User = Depends(current_user),
    db: Session = Depends(get_db, scope="function"),
):
    query, interests, liked_tags = ranked_query(db, user, intent)
    total = db.scalar(select(func.count()).select_from(query.order_by(None).subquery())) or 0
    if not total:
        return None
    selected = db.execute(query.offset(random.Random(seed).randrange(total)).limit(1)).all()
    return hydrate_recommendations(db, user, selected, interests, liked_tags, intent)[0]


@router.put("/activities/{activity_id}/reaction", response_model=ReactionOut)
def react(
    activity_id: int,
    payload: ReactionIn,
    user: User = Depends(current_user),
    db: Session = Depends(get_db, scope="function"),
):
    row = db.get(Activity, activity_id)
    if row is None or row.status != "published" or not eligible(row, user):
        raise HTTPException(
            404, detail={"code": "activity_not_found", "message": "Activity not found"}
        )
    db.execute(
        insert(Reaction)
        .values(user_id=user.id, activity_id=activity_id, value=payload.value)
        .on_conflict_do_update(
            index_elements=[Reaction.user_id, Reaction.activity_id], set_={"value": payload.value}
        )
    )
    db.flush()
    return ReactionOut(activity_id=activity_id, value=payload.value)


@router.delete("/activities/{activity_id}/reaction", status_code=204)
def remove_reaction(
    activity_id: int,
    user: User = Depends(current_user),
    db: Session = Depends(get_db, scope="function"),
):
    db.execute(
        delete(Reaction).where(Reaction.user_id == user.id, Reaction.activity_id == activity_id)
    )
    db.flush()
    return Response(status_code=204)
