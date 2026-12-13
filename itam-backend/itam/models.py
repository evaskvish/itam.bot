"""Relational PostgreSQL domain model. All persisted instants are timezone aware."""

from datetime import UTC, datetime

from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from itam.db import Base


def utcnow() -> datetime:
    return datetime.now(UTC)


class User(Base):
    __tablename__ = "users"
    id: Mapped[int] = mapped_column(primary_key=True)
    telegram_id: Mapped[int] = mapped_column(BigInteger, unique=True)
    first_name: Mapped[str] = mapped_column(String(200))
    username: Mapped[str | None] = mapped_column(String(200))
    photo_url: Mapped[str | None] = mapped_column(String(2048), nullable=True)
    university: Mapped[str] = mapped_column(String(300), default="", server_default="")
    faculty: Mapped[str] = mapped_column(String(300), default="", server_default="")
    study_group: Mapped[str] = mapped_column(String(100), default="", server_default="")
    bio: Mapped[str] = mapped_column(Text, default="", server_default="")
    is_public: Mapped[bool] = mapped_column(Boolean, default=False, server_default=text("false"))
    notifications_enabled: Mapped[bool] = mapped_column(
        Boolean, default=True, server_default=text("true")
    )
    interests: Mapped[list["UserInterest"]] = relationship(
        cascade="all, delete-orphan", lazy="selectin"
    )


class UserInterest(Base):
    __tablename__ = "user_interests"
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), primary_key=True
    )
    tag: Mapped[str] = mapped_column(String(50), primary_key=True)


class AuthSession(Base):
    __tablename__ = "auth_sessions"
    token_hash: Mapped[str] = mapped_column(String(64), primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    revoked: Mapped[bool] = mapped_column(default=False, server_default=text("false"))


class AuthReplay(Base):
    __tablename__ = "auth_replays"
    fingerprint: Mapped[str] = mapped_column(String(64), primary_key=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)


class Activity(Base):
    __tablename__ = "activities"
    __table_args__ = (
        CheckConstraint("kind IN ('event','course','club')", name="ck_activity_kind"),
        CheckConstraint(
            "participation IN ('open','one_click','application')", name="ck_activity_participation"
        ),
        CheckConstraint("status IN ('draft','published','cancelled')", name="ck_activity_status"),
        CheckConstraint("capacity IS NULL OR capacity > 0", name="ck_activity_capacity"),
        Index("ix_activity_status_kind", "status", "kind"),
    )
    id: Mapped[int] = mapped_column(primary_key=True)
    title: Mapped[str] = mapped_column(String(300))
    summary: Mapped[str] = mapped_column(String(1000), default="", server_default="")
    description: Mapped[str] = mapped_column(Text, default="", server_default="")
    kind: Mapped[str] = mapped_column(String(20))
    participation: Mapped[str] = mapped_column(String(20))
    status: Mapped[str] = mapped_column(String(20), default="draft", server_default="draft")
    capacity: Mapped[int | None] = mapped_column(Integer)
    cover_url: Mapped[str | None] = mapped_column(String(2048))
    location: Mapped[str] = mapped_column(String(500), default="", server_default="")
    online: Mapped[bool] = mapped_column(default=False, server_default=text("false"))
    university: Mapped[str | None] = mapped_column(String(300))
    faculty: Mapped[str | None] = mapped_column(String(300))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, server_default=func.now()
    )
    tags: Mapped[list["ActivityTag"]] = relationship(cascade="all, delete-orphan", lazy="selectin")
    sessions: Mapped[list["ActivitySession"]] = relationship(
        cascade="all, delete-orphan", lazy="selectin", order_by="ActivitySession.starts_at"
    )
    questions: Mapped[list["FormQuestion"]] = relationship(
        cascade="all, delete-orphan", lazy="selectin", order_by="FormQuestion.id"
    )


class ActivityTag(Base):
    __tablename__ = "activity_tags"
    activity_id: Mapped[int] = mapped_column(
        ForeignKey("activities.id", ondelete="CASCADE"), primary_key=True
    )
    tag: Mapped[str] = mapped_column(String(50), primary_key=True, index=True)


class ActivitySession(Base):
    __tablename__ = "activity_sessions"
    __table_args__ = (
        CheckConstraint("ends_at > starts_at", name="ck_session_order"),
        CheckConstraint("checkin_closes_at > checkin_opens_at", name="ck_checkin_order"),
        CheckConstraint(
            "checkin_opens_at < ends_at AND checkin_closes_at > starts_at",
            name="ck_checkin_overlaps_session",
        ),
        Index("ix_session_activity_start", "activity_id", "starts_at"),
    )
    id: Mapped[int] = mapped_column(primary_key=True)
    activity_id: Mapped[int] = mapped_column(ForeignKey("activities.id", ondelete="CASCADE"))
    starts_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    ends_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    checkin_opens_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    checkin_closes_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class FormQuestion(Base):
    __tablename__ = "form_questions"
    __table_args__ = (
        UniqueConstraint("activity_id", "key", name="uq_question_activity_key"),
        CheckConstraint("max_length > 0 AND max_length <= 2000", name="ck_question_max_length"),
    )
    id: Mapped[int] = mapped_column(primary_key=True)
    activity_id: Mapped[int] = mapped_column(
        ForeignKey("activities.id", ondelete="CASCADE"), index=True
    )
    key: Mapped[str] = mapped_column(String(100))
    label: Mapped[str] = mapped_column(String(500))
    required: Mapped[bool] = mapped_column(default=True, server_default=text("true"))
    max_length: Mapped[int] = mapped_column(default=2000, server_default="2000")


class Plan(Base):
    __tablename__ = "plans"
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), primary_key=True
    )
    activity_id: Mapped[int] = mapped_column(
        ForeignKey("activities.id", ondelete="CASCADE"), primary_key=True
    )


class Registration(Base):
    __tablename__ = "registrations"
    __table_args__ = (
        UniqueConstraint("user_id", "activity_id", name="uq_registration_user_activity"),
        CheckConstraint(
            "status IN ('pending','confirmed','cancelled','rejected')",
            name="ck_registration_status",
        ),
        Index("ix_registration_activity_status", "activity_id", "status"),
    )
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    activity_id: Mapped[int] = mapped_column(ForeignKey("activities.id", ondelete="CASCADE"))
    status: Mapped[str] = mapped_column(String(20))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, server_default=func.now()
    )
    answers: Mapped[list["Answer"]] = relationship(cascade="all, delete-orphan", lazy="selectin")


class Answer(Base):
    __tablename__ = "answers"
    registration_id: Mapped[int] = mapped_column(
        ForeignKey("registrations.id", ondelete="CASCADE"), primary_key=True
    )
    question_id: Mapped[int] = mapped_column(
        ForeignKey("form_questions.id", ondelete="CASCADE"), primary_key=True
    )
    value: Mapped[str] = mapped_column(String(2000))


class CheckinToken(Base):
    __tablename__ = "checkin_tokens"
    id: Mapped[int] = mapped_column(primary_key=True)
    session_id: Mapped[int] = mapped_column(
        ForeignKey("activity_sessions.id", ondelete="CASCADE"), index=True
    )
    token_hash: Mapped[str] = mapped_column(String(64), unique=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    created_by: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))


class Attendance(Base):
    __tablename__ = "attendances"
    __table_args__ = (UniqueConstraint("user_id", "session_id", name="uq_attendance_user_session"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    session_id: Mapped[int] = mapped_column(
        ForeignKey("activity_sessions.id", ondelete="CASCADE"), index=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, server_default=func.now()
    )


class XPTransaction(Base):
    __tablename__ = "xp_transactions"
    __table_args__ = (CheckConstraint("amount > 0", name="ck_xp_positive"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    attendance_id: Mapped[int] = mapped_column(
        ForeignKey("attendances.id", ondelete="CASCADE"), unique=True
    )
    amount: Mapped[int] = mapped_column(Integer)
    rule_version: Mapped[str] = mapped_column(String(50))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, server_default=func.now()
    )


class ServiceCard(Base):
    __tablename__ = "service_cards"
    id: Mapped[int] = mapped_column(primary_key=True)
    title: Mapped[str] = mapped_column(String(300))
    description: Mapped[str] = mapped_column(Text)
    url: Mapped[str | None] = mapped_column(String(2048))
    kind: Mapped[str] = mapped_column(String(100))
    synthetic: Mapped[bool] = mapped_column(default=True, server_default=text("true"))


class Mentor(Base):
    __tablename__ = "mentors"
    id: Mapped[int] = mapped_column(primary_key=True)
    display_name: Mapped[str] = mapped_column(String(200))
    bio: Mapped[str] = mapped_column(Text)
    specialization: Mapped[str] = mapped_column(String(200), index=True)
    available: Mapped[bool] = mapped_column(default=True, server_default=text("true"))
    synthetic: Mapped[bool] = mapped_column(default=True, server_default=text("true"))


class MentorRequest(Base):
    __tablename__ = "mentor_requests"
    __table_args__ = (
        CheckConstraint(
            "status IN ('submitted','accepted','rejected','cancelled')",
            name="ck_mentor_request_status",
        ),
    )
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    mentor_id: Mapped[int | None] = mapped_column(ForeignKey("mentors.id", ondelete="SET NULL"))
    message: Mapped[str] = mapped_column(String(2000))
    status: Mapped[str] = mapped_column(String(20), default="submitted", server_default="submitted")
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, server_default=func.now()
    )


class Reaction(Base):
    __tablename__ = "reactions"
    __table_args__ = (CheckConstraint("value IN ('like','dislike')", name="ck_reaction_value"),)
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), primary_key=True
    )
    activity_id: Mapped[int] = mapped_column(
        ForeignKey("activities.id", ondelete="CASCADE"), primary_key=True
    )
    value: Mapped[str] = mapped_column(String(10))


class RateLimitBucket(Base):
    __tablename__ = "rate_limit_buckets"
    __table_args__ = (CheckConstraint("count > 0", name="ck_rate_limit_count"),)
    key: Mapped[str] = mapped_column(String(100), primary_key=True)
    count: Mapped[int] = mapped_column(Integer)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
