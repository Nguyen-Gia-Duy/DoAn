"""Add department_subjects table for subject-department relationships.

Revision ID: 0006_department_subjects
Revises: 0005_face_challenges
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import mysql

revision: str = "0006_department_subjects"
down_revision: Union[str, None] = "0005_face_challenges"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "department_subjects",
        sa.Column("department_id", mysql.BIGINT(unsigned=True), nullable=False),
        sa.Column("subject_id", mysql.BIGINT(unsigned=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["department_id"],
            ["departments.department_id"],
            ondelete="CASCADE",
            name="fk_dept_subjects_department",
        ),
        sa.ForeignKeyConstraint(
            ["subject_id"],
            ["subjects.subject_id"],
            ondelete="CASCADE",
            name="fk_dept_subjects_subject",
        ),
        sa.PrimaryKeyConstraint("department_id", "subject_id", name="pk_department_subjects"),
        mysql_charset="utf8mb4",
        mysql_collate="utf8mb4_unicode_ci",
        mysql_engine="InnoDB",
    )
    op.create_index(
        "idx_dept_subjects_subject",
        "department_subjects",
        ["subject_id"],
    )
    op.create_index(
        "idx_dept_subjects_dept",
        "department_subjects",
        ["department_id"],
    )


def downgrade() -> None:
    op.drop_table("department_subjects")
