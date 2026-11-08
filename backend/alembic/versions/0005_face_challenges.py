"""Add persistent single-use face challenges.

Revision ID: 0005_face_challenges
Revises: 0004_attendance_review_requests
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import mysql


revision: str = "0005_face_challenges"
down_revision: Union[str, None] = "0004_attendance_review_requests"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "face_challenges",
        sa.Column("challenge_id", sa.String(length=36), nullable=False),
        sa.Column("user_id", mysql.BIGINT(unsigned=True), nullable=False),
        sa.Column("purpose", sa.String(length=24), nullable=False),
        sa.Column("attendance_session_id", mysql.BIGINT(unsigned=True), nullable=True),
        sa.Column("round_type", sa.String(length=16), nullable=True),
        sa.Column("actions", sa.JSON(), nullable=False),
        sa.Column("issued_at", mysql.DATETIME(fsp=6), nullable=False),
        sa.Column("expires_at", mysql.DATETIME(fsp=6), nullable=False),
        sa.Column("consumed_at", mysql.DATETIME(fsp=6), nullable=True),
        sa.CheckConstraint(
            "(purpose = 'REGISTRATION' AND attendance_session_id IS NULL AND round_type IS NULL) "
            "OR (purpose = 'ATTENDANCE' AND attendance_session_id IS NOT NULL "
            "AND round_type IN ('CHECK_IN', 'CHECK_OUT'))",
            name="chk_face_challenge_scope",
        ),
        sa.ForeignKeyConstraint(
            ["user_id"], ["users.user_id"], ondelete="CASCADE",
            name="fk_face_challenges_user",
        ),
        sa.ForeignKeyConstraint(
            ["attendance_session_id"],
            ["attendance_sessions.attendance_session_id"],
            ondelete="CASCADE",
            name="fk_face_challenges_session",
        ),
        sa.PrimaryKeyConstraint("challenge_id"),
        mysql_charset="utf8mb4",
        mysql_collate="utf8mb4_unicode_ci",
        mysql_engine="InnoDB",
    )
    op.create_index(
        "idx_face_challenges_user_expiry",
        "face_challenges",
        ["user_id", "expires_at"],
    )
    op.create_index(
        "idx_face_challenges_expiry",
        "face_challenges",
        ["expires_at"],
    )


def downgrade() -> None:
    raise RuntimeError(
        "Face challenges are security audit state; restore from a verified backup "
        "instead of dropping their table."
    )
