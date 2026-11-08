"""Add student attendance review workflow.

Revision ID: 0004_attendance_review_requests
Revises: 0003_attendance_rounds
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import mysql


revision: str = "0004_attendance_review_requests"
down_revision: Union[str, None] = "0003_attendance_rounds"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "attendance_review_requests",
        sa.Column(
            "attendance_review_request_id",
            mysql.BIGINT(unsigned=True),
            autoincrement=True,
            nullable=False,
        ),
        sa.Column("attendance_record_id", mysql.BIGINT(unsigned=True), nullable=False),
        sa.Column("student_id", mysql.BIGINT(unsigned=True), nullable=False),
        sa.Column(
            "round_type",
            sa.Enum("CHECK_IN", "CHECK_OUT", name="attendance_review_round"),
            nullable=True,
        ),
        sa.Column("reason", sa.String(length=1000), nullable=False),
        sa.Column(
            "request_status",
            sa.Enum("PENDING", "ACCEPTED", "REJECTED", name="attendancereviewstatus"),
            server_default="PENDING",
            nullable=False,
        ),
        sa.Column("pending_key", sa.String(length=64), nullable=True),
        sa.Column("response", sa.String(length=1000), nullable=True),
        sa.Column("reviewed_by", mysql.BIGINT(unsigned=True), nullable=True),
        sa.Column("reviewed_at", mysql.DATETIME(fsp=6), nullable=True),
        sa.Column(
            "before_status",
            sa.Enum(
                "PRESENT", "LATE", "ABSENT", "EXCUSED", "NEEDS_REVIEW",
                name="attendancereviewbeforestatus",
            ),
            nullable=True,
        ),
        sa.Column(
            "after_status",
            sa.Enum(
                "PRESENT", "LATE", "ABSENT", "EXCUSED", "NEEDS_REVIEW",
                name="attendancereviewafterstatus",
            ),
            nullable=True,
        ),
        sa.Column(
            "created_at",
            mysql.DATETIME(fsp=6),
            server_default=sa.text(
                "CURRENT_TIMESTAMP(6)"
                if op.get_bind().dialect.name == "mysql"
                else "CURRENT_TIMESTAMP"
            ),
            nullable=False,
        ),
        sa.CheckConstraint(
            "(request_status = 'PENDING' AND pending_key IS NOT NULL) OR "
            "(request_status <> 'PENDING' AND pending_key IS NULL)",
            name="chk_attendance_review_pending_key",
        ),
        sa.CheckConstraint(
            "(reviewed_at IS NULL AND reviewed_by IS NULL) OR "
            "(reviewed_at IS NOT NULL AND reviewed_by IS NOT NULL)",
            name="chk_attendance_review_decision_actor",
        ),
        sa.ForeignKeyConstraint(
            ["attendance_record_id"],
            ["attendance_records.attendance_record_id"],
            ondelete="RESTRICT",
            name="fk_attendance_review_record",
        ),
        sa.ForeignKeyConstraint(
            ["student_id"],
            ["students.student_id"],
            ondelete="RESTRICT",
            name="fk_attendance_review_student",
        ),
        sa.ForeignKeyConstraint(
            ["reviewed_by"],
            ["users.user_id"],
            ondelete="RESTRICT",
            name="fk_attendance_review_reviewer",
        ),
        sa.PrimaryKeyConstraint("attendance_review_request_id"),
        sa.UniqueConstraint("pending_key", name="uq_attendance_review_pending_key"),
        mysql_charset="utf8mb4",
        mysql_collate="utf8mb4_unicode_ci",
        mysql_engine="InnoDB",
    )
    op.create_index(
        "idx_attendance_review_student_time",
        "attendance_review_requests",
        ["student_id", "created_at"],
    )
    op.create_index(
        "idx_attendance_review_status_time",
        "attendance_review_requests",
        ["request_status", "created_at"],
    )


def downgrade() -> None:
    raise RuntimeError(
        "Attendance review requests and decisions are audit records; restore from a "
        "verified backup instead of deleting them."
    )
