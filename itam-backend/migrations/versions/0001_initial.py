"""Initial relational ITAM schema and concurrency guards."""

import sqlalchemy as sa
from alembic import op

revision = "0001_initial"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Explicit, versioned schema: never imports mutable application metadata.
    op.create_table(
        "activities",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("title", sa.String(length=300), nullable=False),
        sa.Column("summary", sa.String(length=1000), server_default="", nullable=False),
        sa.Column("description", sa.Text(), server_default="", nullable=False),
        sa.Column("kind", sa.String(length=20), nullable=False),
        sa.Column("participation", sa.String(length=20), nullable=False),
        sa.Column("status", sa.String(length=20), server_default="draft", nullable=False),
        sa.Column("capacity", sa.Integer(), nullable=True),
        sa.Column("cover_url", sa.String(length=2048), nullable=True),
        sa.Column("location", sa.String(length=500), server_default="", nullable=False),
        sa.Column("online", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        sa.Column("university", sa.String(length=300), nullable=True),
        sa.Column("faculty", sa.String(length=300), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint("kind IN ('event','course','club')", name="ck_activity_kind"),
        sa.CheckConstraint(
            "participation IN ('open','one_click','application')", name="ck_activity_participation"
        ),
        sa.CheckConstraint(
            "status IN ('draft','published','cancelled')", name="ck_activity_status"
        ),
        sa.CheckConstraint("capacity IS NULL OR capacity > 0", name="ck_activity_capacity"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_activity_status_kind", "activities", ["status", "kind"], unique=False)
    op.create_table(
        "auth_replays",
        sa.Column("fingerprint", sa.String(length=64), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("fingerprint"),
    )
    op.create_index(
        op.f("ix_auth_replays_expires_at"), "auth_replays", ["expires_at"], unique=False
    )
    op.create_table(
        "mentors",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("display_name", sa.String(length=200), nullable=False),
        sa.Column("bio", sa.Text(), nullable=False),
        sa.Column("specialization", sa.String(length=200), nullable=False),
        sa.Column("available", sa.Boolean(), server_default=sa.text("true"), nullable=False),
        sa.Column("synthetic", sa.Boolean(), server_default=sa.text("true"), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_mentors_specialization"), "mentors", ["specialization"], unique=False)
    op.create_table(
        "rate_limit_buckets",
        sa.Column("key", sa.String(length=100), nullable=False),
        sa.Column("count", sa.Integer(), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("count > 0", name="ck_rate_limit_count"),
        sa.PrimaryKeyConstraint("key"),
    )
    op.create_index(
        op.f("ix_rate_limit_buckets_expires_at"), "rate_limit_buckets", ["expires_at"], unique=False
    )
    op.create_table(
        "service_cards",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("title", sa.String(length=300), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("url", sa.String(length=2048), nullable=True),
        sa.Column("kind", sa.String(length=100), nullable=False),
        sa.Column("synthetic", sa.Boolean(), server_default=sa.text("true"), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_table(
        "users",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("telegram_id", sa.BigInteger(), nullable=False),
        sa.Column("first_name", sa.String(length=200), nullable=False),
        sa.Column("username", sa.String(length=200), nullable=True),
        sa.Column("university", sa.String(length=300), server_default="", nullable=False),
        sa.Column("faculty", sa.String(length=300), server_default="", nullable=False),
        sa.Column("study_group", sa.String(length=100), server_default="", nullable=False),
        sa.Column("bio", sa.Text(), server_default="", nullable=False),
        sa.Column("is_public", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        sa.Column(
            "notifications_enabled", sa.Boolean(), server_default=sa.text("true"), nullable=False
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("telegram_id"),
    )
    op.create_table(
        "activity_sessions",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("activity_id", sa.Integer(), nullable=False),
        sa.Column("starts_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("ends_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("checkin_opens_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("checkin_closes_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("checkin_closes_at > checkin_opens_at", name="ck_checkin_order"),
        sa.CheckConstraint(
            "checkin_opens_at < ends_at AND checkin_closes_at > starts_at",
            name="ck_checkin_overlaps_session",
        ),
        sa.CheckConstraint("ends_at > starts_at", name="ck_session_order"),
        sa.ForeignKeyConstraint(["activity_id"], ["activities.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        op.f("ix_activity_sessions_starts_at"), "activity_sessions", ["starts_at"], unique=False
    )
    op.create_index(
        "ix_session_activity_start", "activity_sessions", ["activity_id", "starts_at"], unique=False
    )
    op.create_table(
        "activity_tags",
        sa.Column("activity_id", sa.Integer(), nullable=False),
        sa.Column("tag", sa.String(length=50), nullable=False),
        sa.ForeignKeyConstraint(["activity_id"], ["activities.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("activity_id", "tag"),
    )
    op.create_index(op.f("ix_activity_tags_tag"), "activity_tags", ["tag"], unique=False)
    op.create_table(
        "auth_sessions",
        sa.Column("token_hash", sa.String(length=64), nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("revoked", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("token_hash"),
    )
    op.create_index(
        op.f("ix_auth_sessions_expires_at"), "auth_sessions", ["expires_at"], unique=False
    )
    op.create_index(op.f("ix_auth_sessions_user_id"), "auth_sessions", ["user_id"], unique=False)
    op.create_table(
        "form_questions",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("activity_id", sa.Integer(), nullable=False),
        sa.Column("key", sa.String(length=100), nullable=False),
        sa.Column("label", sa.String(length=500), nullable=False),
        sa.Column("required", sa.Boolean(), server_default=sa.text("true"), nullable=False),
        sa.Column("max_length", sa.Integer(), server_default="2000", nullable=False),
        sa.CheckConstraint("max_length > 0 AND max_length <= 2000", name="ck_question_max_length"),
        sa.ForeignKeyConstraint(["activity_id"], ["activities.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("activity_id", "key", name="uq_question_activity_key"),
    )
    op.create_index(
        op.f("ix_form_questions_activity_id"), "form_questions", ["activity_id"], unique=False
    )
    op.create_table(
        "mentor_requests",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("mentor_id", sa.Integer(), nullable=True),
        sa.Column("message", sa.String(length=2000), nullable=False),
        sa.Column("status", sa.String(length=20), server_default="submitted", nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "status IN ('submitted','accepted','rejected','cancelled')",
            name="ck_mentor_request_status",
        ),
        sa.ForeignKeyConstraint(["mentor_id"], ["mentors.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        op.f("ix_mentor_requests_user_id"), "mentor_requests", ["user_id"], unique=False
    )
    op.create_table(
        "plans",
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("activity_id", sa.Integer(), nullable=False),
        sa.ForeignKeyConstraint(["activity_id"], ["activities.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("user_id", "activity_id"),
    )
    op.create_table(
        "reactions",
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("activity_id", sa.Integer(), nullable=False),
        sa.Column("value", sa.String(length=10), nullable=False),
        sa.CheckConstraint("value IN ('like','dislike')", name="ck_reaction_value"),
        sa.ForeignKeyConstraint(["activity_id"], ["activities.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("user_id", "activity_id"),
    )
    op.create_table(
        "registrations",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("activity_id", sa.Integer(), nullable=False),
        sa.Column("status", sa.String(length=20), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "status IN ('pending','confirmed','cancelled','rejected')",
            name="ck_registration_status",
        ),
        sa.ForeignKeyConstraint(["activity_id"], ["activities.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("user_id", "activity_id", name="uq_registration_user_activity"),
    )
    op.create_index(
        "ix_registration_activity_status", "registrations", ["activity_id", "status"], unique=False
    )
    op.create_index(op.f("ix_registrations_user_id"), "registrations", ["user_id"], unique=False)
    op.create_table(
        "user_interests",
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("tag", sa.String(length=50), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("user_id", "tag"),
    )
    op.create_table(
        "answers",
        sa.Column("registration_id", sa.Integer(), nullable=False),
        sa.Column("question_id", sa.Integer(), nullable=False),
        sa.Column("value", sa.String(length=2000), nullable=False),
        sa.ForeignKeyConstraint(["question_id"], ["form_questions.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["registration_id"], ["registrations.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("registration_id", "question_id"),
    )
    op.create_table(
        "attendances",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("session_id", sa.Integer(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["session_id"], ["activity_sessions.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("user_id", "session_id", name="uq_attendance_user_session"),
    )
    op.create_index(op.f("ix_attendances_session_id"), "attendances", ["session_id"], unique=False)
    op.create_index(op.f("ix_attendances_user_id"), "attendances", ["user_id"], unique=False)
    op.create_table(
        "checkin_tokens",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("session_id", sa.Integer(), nullable=False),
        sa.Column("token_hash", sa.String(length=64), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_by", sa.Integer(), nullable=False),
        sa.ForeignKeyConstraint(["created_by"], ["users.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["session_id"], ["activity_sessions.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("token_hash"),
    )
    op.create_index(
        op.f("ix_checkin_tokens_expires_at"), "checkin_tokens", ["expires_at"], unique=False
    )
    op.create_index(
        op.f("ix_checkin_tokens_session_id"), "checkin_tokens", ["session_id"], unique=False
    )
    op.create_table(
        "xp_transactions",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("attendance_id", sa.Integer(), nullable=False),
        sa.Column("amount", sa.Integer(), nullable=False),
        sa.Column("rule_version", sa.String(length=50), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint("amount > 0", name="ck_xp_positive"),
        sa.ForeignKeyConstraint(["attendance_id"], ["attendances.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("attendance_id"),
    )
    op.create_index(
        op.f("ix_xp_transactions_user_id"), "xp_transactions", ["user_id"], unique=False
    )
    install_guards()


def downgrade() -> None:
    op.execute("DROP FUNCTION IF EXISTS guard_activity_capacity() CASCADE")
    op.execute("DROP FUNCTION IF EXISTS guard_registration_capacity() CASCADE")
    op.drop_table("xp_transactions")
    op.drop_table("checkin_tokens")
    op.drop_table("attendances")
    op.drop_table("answers")
    op.drop_table("user_interests")
    op.drop_table("registrations")
    op.drop_table("reactions")
    op.drop_table("plans")
    op.drop_table("mentor_requests")
    op.drop_table("form_questions")
    op.drop_table("auth_sessions")
    op.drop_table("activity_tags")
    op.drop_table("activity_sessions")
    op.drop_table("users")
    op.drop_table("service_cards")
    op.drop_table("rate_limit_buckets")
    op.drop_table("mentors")
    op.drop_table("auth_replays")
    op.drop_table("activities")


def install_guards() -> None:
    # The parent row serializes all writers, including clients bypassing the API.
    op.execute("""
    CREATE FUNCTION guard_registration_capacity() RETURNS trigger LANGUAGE plpgsql AS $$
    DECLARE cap integer; occupied bigint;
    BEGIN
      IF TG_OP = 'UPDATE' AND NEW.activity_id <> OLD.activity_id THEN
        RAISE EXCEPTION 'registration_activity_immutable' USING ERRCODE = '23514';
      END IF;
      IF TG_OP = 'DELETE' THEN
        UPDATE activities SET id = id WHERE id = OLD.activity_id;
        RETURN OLD;
      END IF;
      -- Updating the locked parent also advances its MVCC version. This makes
      -- stale REPEATABLE READ writers fail serialization instead of overbooking.
      UPDATE activities SET id = id WHERE id = NEW.activity_id RETURNING capacity INTO cap;
      IF cap IS NOT NULL AND NEW.status IN ('pending', 'confirmed') THEN
        SELECT count(*) INTO occupied FROM registrations
          WHERE activity_id = NEW.activity_id AND status IN ('pending', 'confirmed')
            AND id IS DISTINCT FROM NEW.id;
        IF occupied >= cap THEN
          RAISE EXCEPTION 'activity_capacity_exceeded' USING ERRCODE = '23514',
            CONSTRAINT = 'ck_registration_capacity';
        END IF;
      END IF;
      RETURN NEW;
    END $$;
    CREATE TRIGGER registration_capacity_guard BEFORE INSERT OR UPDATE OR DELETE
      ON registrations FOR EACH ROW EXECUTE FUNCTION guard_registration_capacity();
    """)
    op.execute("""
    CREATE FUNCTION guard_activity_capacity() RETURNS trigger LANGUAGE plpgsql AS $$
    BEGIN
      IF NEW.capacity IS NOT NULL AND NEW.capacity < (
        SELECT count(*) FROM registrations WHERE activity_id = NEW.id
          AND status IN ('pending', 'confirmed')
      ) THEN
        RAISE EXCEPTION 'activity_capacity_below_enrollment' USING ERRCODE = '23514',
          CONSTRAINT = 'ck_registration_capacity';
      END IF;
      RETURN NEW;
    END $$;
    CREATE TRIGGER activity_capacity_guard BEFORE UPDATE OF capacity ON activities
      FOR EACH ROW EXECUTE FUNCTION guard_activity_capacity();
    """)
