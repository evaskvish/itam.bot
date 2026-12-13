"""Persist optional verified Telegram profile photo URL.

Revision ID: 0002_user_photo
Revises: 0001_initial
"""

import sqlalchemy as sa
from alembic import op

revision = "0002_user_photo"
down_revision = "0001_initial"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("users", sa.Column("photo_url", sa.String(length=2048), nullable=True))


def downgrade() -> None:
    op.drop_column("users", "photo_url")
