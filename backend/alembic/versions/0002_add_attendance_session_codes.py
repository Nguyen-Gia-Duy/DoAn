"""Add persistent public codes for attendance sessions.

Revision ID: 0002_add_attendance_session_codes
Revises: 0001_add_email_otps_and_pending_status
"""
import secrets
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import mysql


revision: str = "0002_add_attendance_session_codes"
down_revision: Union[str, None] = "0001_add_email_otps_and_pending_status"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

_CODE_ALPHABET = "23456789ABCDEFGHJKLMNPQRSTUVWXYZ"
_CODE_PREFIX = "DD-"
_CODE_LENGTH = 6
_CODE_UNIQUE = "uq_attendance_sessions_session_code"


def _new_code() -> str:
    return _CODE_PREFIX + "".join(
        secrets.choice(_CODE_ALPHABET) for _ in range(_CODE_LENGTH)
    )


def upgrade() -> None:
    connection = op.get_bind()
    inspector = sa.inspect(connection)
    if "attendance_sessions" not in inspector.get_table_names():
        raise RuntimeError("attendance_sessions must exist before session-code migration.")

    column_names = {column["name"] for column in inspector.get_columns("attendance_sessions")}
    if "session_code" not in column_names:
        op.add_column(
            "attendance_sessions",
            sa.Column("session_code", mysql.VARCHAR(length=9), nullable=True),
        )

    existing_codes = set(
        connection.execute(
            sa.text(
                "SELECT `session_code` FROM `attendance_sessions` "
                "WHERE `session_code` IS NOT NULL"
            )
        ).scalars()
    )
    pending_ids = connection.execute(
        sa.text(
            "SELECT `attendance_session_id` FROM `attendance_sessions` "
            "WHERE `session_code` IS NULL ORDER BY `attendance_session_id`"
        )
    ).scalars().all()
    for session_id in pending_ids:
        for _ in range(20):
            code = _new_code()
            if code not in existing_codes:
                existing_codes.add(code)
                connection.execute(
                    sa.text(
                        "UPDATE `attendance_sessions` SET `session_code` = :code "
                        "WHERE `attendance_session_id` = :session_id "
                        "AND `session_code` IS NULL"
                    ),
                    {"code": code, "session_id": session_id},
                )
                break
        else:
            raise RuntimeError("Could not generate a unique attendance session code.")

    duplicate_code = connection.execute(
        sa.text(
            "SELECT `session_code` FROM `attendance_sessions` "
            "GROUP BY `session_code` HAVING COUNT(*) > 1 LIMIT 1"
        )
    ).first()
    if duplicate_code:
        raise RuntimeError("Duplicate session codes exist; resolve them before migration.")

    unique_names = {
        constraint.get("name")
        for constraint in sa.inspect(connection).get_unique_constraints("attendance_sessions")
    }
    if _CODE_UNIQUE not in unique_names:
        op.create_unique_constraint(
            _CODE_UNIQUE,
            "attendance_sessions",
            ["session_code"],
        )

    refreshed_columns = {
        column["name"]: column
        for column in sa.inspect(connection).get_columns("attendance_sessions")
    }
    if refreshed_columns["session_code"]["nullable"]:
        op.alter_column(
            "attendance_sessions",
            "session_code",
            existing_type=mysql.VARCHAR(length=9),
            nullable=False,
        )


def downgrade() -> None:
    raise RuntimeError(
        "Session codes may already have been shared; removing them would lose "
        "persistent identifiers. Restore from a verified backup instead."
    )
