"""Add per-round attendance results.

Revision ID: 0003_attendance_rounds
Revises: 0002_add_attendance_session_codes
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import mysql


revision: str = "0003_attendance_rounds"
down_revision: Union[str, None] = "0002_add_attendance_session_codes"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "attendance_round_records",
        sa.Column(
            "attendance_round_record_id",
            mysql.BIGINT(unsigned=True),
            autoincrement=True,
            nullable=False,
        ),
        sa.Column("attendance_session_id", mysql.BIGINT(unsigned=True), nullable=False),
        sa.Column("class_section_id", mysql.BIGINT(unsigned=True), nullable=False),
        sa.Column("student_id", mysql.BIGINT(unsigned=True), nullable=False),
        sa.Column(
            "round_type",
            sa.Enum("CHECK_IN", "CHECK_OUT", name="attendanceroundtype"),
            nullable=False,
        ),
        sa.Column(
            "attendance_status",
            sa.Enum(
                "PRESENT", "LATE", "ABSENT", "EXCUSED", "NEEDS_REVIEW",
                name="attendancestatus",
            ),
            nullable=False,
        ),
        sa.Column(
            "recognition_status",
            sa.Enum(
                "NOT_ATTEMPTED", "MATCHED", "NO_MATCH", "MANUAL",
                name="recognitionstatus",
            ),
            server_default="NOT_ATTEMPTED",
            nullable=False,
        ),
        sa.Column(
            "attendance_source",
            sa.Enum("FACE", "MANUAL", "SYSTEM", name="attendancesource"),
            server_default="SYSTEM",
            nullable=False,
        ),
        sa.Column("similarity_score", mysql.DECIMAL(precision=7, scale=6), nullable=True),
        sa.Column("marked_at", mysql.DATETIME(fsp=6), nullable=True),
        sa.Column("updated_by", mysql.BIGINT(unsigned=True), nullable=True),
        sa.Column(
            "created_at",
            mysql.DATETIME(fsp=6),
            server_default=sa.text("CURRENT_TIMESTAMP(6)"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            mysql.DATETIME(fsp=6),
            server_default=sa.text("CURRENT_TIMESTAMP(6)"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["attendance_session_id", "class_section_id"],
            ["attendance_sessions.attendance_session_id", "attendance_sessions.class_section_id"],
            ondelete="RESTRICT",
            name="fk_attendance_round_session_section",
        ),
        sa.ForeignKeyConstraint(
            ["student_id", "class_section_id"],
            ["enrollments.student_id", "enrollments.class_section_id"],
            ondelete="RESTRICT",
            name="fk_attendance_round_enrollment",
        ),
        sa.ForeignKeyConstraint(
            ["updated_by"],
            ["users.user_id"],
            ondelete="SET NULL",
            name="fk_attendance_round_updated_by",
        ),
        sa.PrimaryKeyConstraint("attendance_round_record_id"),
        sa.UniqueConstraint(
            "attendance_session_id",
            "student_id",
            "round_type",
            name="uq_attendance_round_session_student_type",
        ),
        sa.CheckConstraint(
            "similarity_score IS NULL OR (similarity_score >= 0 AND similarity_score <= 1)",
            name="chk_attendance_round_similarity",
        ),
        mysql_charset="utf8mb4",
        mysql_collate="utf8mb4_unicode_ci",
        mysql_engine="InnoDB",
    )
    op.create_index(
        "idx_attendance_round_session_type_status",
        "attendance_round_records",
        ["attendance_session_id", "round_type", "attendance_status"],
    )
    op.create_index(
        "idx_attendance_round_student_time",
        "attendance_round_records",
        ["student_id", "marked_at"],
    )
    op.add_column(
        "attendance_adjustments",
        sa.Column(
            "round_type",
            sa.Enum("CHECK_IN", "CHECK_OUT", name="attendanceadjustmentround"),
            nullable=True,
        ),
    )


def downgrade() -> None:
    raise RuntimeError(
        "Attendance rounds contain audit and attendance results; restore from a "
        "verified backup instead of deleting them."
    )
