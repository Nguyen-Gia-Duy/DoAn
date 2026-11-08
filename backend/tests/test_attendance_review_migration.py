import importlib.util
from pathlib import Path

import pytest
from alembic.migration import MigrationContext
from alembic.operations import Operations
from sqlalchemy import create_engine, inspect, text
from sqlalchemy.exc import IntegrityError


MIGRATION_FILE = (
    Path(__file__).parents[1]
    / "alembic"
    / "versions"
    / "0004_attendance_review_requests.py"
)


def test_review_migration_creates_pending_unique_workflow_on_scratch_database():
    spec = importlib.util.spec_from_file_location("attendance_review_migration", MIGRATION_FILE)
    assert spec and spec.loader
    migration = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(migration)

    engine = create_engine("sqlite://")
    try:
        with engine.begin() as connection:
            connection.execute(text(
                "CREATE TABLE attendance_records (attendance_record_id BIGINT PRIMARY KEY)"
            ))
            connection.execute(text("CREATE TABLE students (student_id BIGINT PRIMARY KEY)"))
            connection.execute(text("CREATE TABLE users (user_id BIGINT PRIMARY KEY)"))
            connection.execute(text("INSERT INTO attendance_records VALUES (1)"))
            connection.execute(text("INSERT INTO students VALUES (1)"))
            connection.execute(text("INSERT INTO users VALUES (1)"))
            context = MigrationContext.configure(connection)
            with Operations.context(context):
                migration.upgrade()

            inspector = inspect(connection)
            columns = {
                column["name"]
                for column in inspector.get_columns("attendance_review_requests")
            }
            assert {
                "attendance_record_id",
                "student_id",
                "request_status",
                "pending_key",
                "reviewed_by",
                "reviewed_at",
            } <= columns
            assert "uq_attendance_review_pending_key" in {
                constraint["name"]
                for constraint in inspector.get_unique_constraints("attendance_review_requests")
            }

            row = {
                "attendance_review_request_id": 1,
                "attendance_record_id": 1,
                "student_id": 1,
                "round_type": "CHECK_IN",
                "reason": "Please review this attendance result.",
                "request_status": "PENDING",
                "pending_key": "1:CHECK_IN",
            }
            connection.execute(
                text("""INSERT INTO attendance_review_requests (
                    attendance_review_request_id, attendance_record_id, student_id,
                    round_type, reason, request_status, pending_key
                ) VALUES (
                    :attendance_review_request_id, :attendance_record_id, :student_id,
                    :round_type, :reason, :request_status, :pending_key
                )"""),
                row,
            )
            duplicate = dict(row, attendance_review_request_id=2)
            with pytest.raises(IntegrityError):
                connection.execute(
                    text("""INSERT INTO attendance_review_requests (
                        attendance_review_request_id, attendance_record_id, student_id,
                        round_type, reason, request_status, pending_key
                    ) VALUES (
                        :attendance_review_request_id, :attendance_record_id, :student_id,
                        :round_type, :reason, :request_status, :pending_key
                    )"""),
                    duplicate,
                )
            connection.execute(text("""UPDATE attendance_review_requests SET
                request_status='ACCEPTED', pending_key=NULL, reviewed_by=1,
                reviewed_at=CURRENT_TIMESTAMP, before_status='ABSENT',
                after_status='PRESENT'
                WHERE attendance_review_request_id=1"""))
            connection.execute(
                text("""INSERT INTO attendance_review_requests (
                    attendance_review_request_id, attendance_record_id, student_id,
                    round_type, reason, request_status, pending_key
                ) VALUES (2,1,1,'CHECK_IN','Please review a new issue.','PENDING','1:CHECK_IN')""")
            )
    finally:
        engine.dispose()
