from datetime import datetime

import pytest

from sqlalchemy import create_engine, event, text
from sqlalchemy.orm import Session

from backend.app.models.attendance_record import (
    AttendanceRecord,
    AttendanceSource,
    AttendanceStatus,
)
from backend.app.models.attendance_round_record import (
    AttendanceRoundRecord,
    AttendanceRoundType,
)
from backend.app.models.attendance_session import AttendanceSession, SessionStatus
from backend.app.services.attendance_service import AttendanceService


def _create_attendance_schema(engine):
    statements = [
        """CREATE TABLE attendance_sessions (
            attendance_session_id INTEGER PRIMARY KEY,
            class_section_id INTEGER NOT NULL,
            session_code TEXT NOT NULL,
            schedule_id INTEGER,
            session_date DATE NOT NULL,
            scheduled_start_at DATETIME NOT NULL,
            scheduled_end_at DATETIME NOT NULL,
            opened_at DATETIME,
            closed_at DATETIME,
            late_after_minutes INTEGER NOT NULL,
            session_status TEXT NOT NULL,
            created_by INTEGER NOT NULL,
            created_at DATETIME NOT NULL
        )""",
        """CREATE TABLE enrollments (
            enrollment_id INTEGER PRIMARY KEY,
            student_id INTEGER NOT NULL,
            class_section_id INTEGER NOT NULL,
            enrollment_status TEXT NOT NULL,
            enrolled_at DATETIME,
            status_changed_at DATETIME,
            created_by INTEGER
        )""",
        """CREATE TABLE attendance_records (
            attendance_record_id INTEGER PRIMARY KEY AUTOINCREMENT,
            attendance_session_id INTEGER NOT NULL,
            class_section_id INTEGER NOT NULL,
            student_id INTEGER NOT NULL,
            attendance_status TEXT NOT NULL,
            recognition_status TEXT NOT NULL,
            similarity_score NUMERIC,
            attendance_source TEXT NOT NULL,
            marked_at DATETIME,
            updated_by INTEGER,
            note TEXT,
            created_at DATETIME NOT NULL,
            updated_at DATETIME NOT NULL,
            UNIQUE (attendance_session_id, student_id)
        )""",
        """CREATE TABLE attendance_round_records (
            attendance_round_record_id INTEGER PRIMARY KEY AUTOINCREMENT,
            attendance_session_id INTEGER NOT NULL,
            class_section_id INTEGER NOT NULL,
            student_id INTEGER NOT NULL,
            round_type TEXT NOT NULL,
            attendance_status TEXT NOT NULL,
            recognition_status TEXT NOT NULL,
            attendance_source TEXT NOT NULL,
            similarity_score NUMERIC,
            marked_at DATETIME,
            updated_by INTEGER,
            created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
            updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
            UNIQUE (attendance_session_id, student_id, round_type)
        )""",
        """CREATE TABLE audit_logs (
            audit_log_id INTEGER PRIMARY KEY AUTOINCREMENT,
            actor_user_id INTEGER,
            action_code TEXT NOT NULL,
            entity_type TEXT NOT NULL,
            entity_id TEXT,
            details JSON,
            ip_address TEXT,
            request_id TEXT,
            occurred_at DATETIME NOT NULL
        )""",
    ]
    with engine.begin() as connection:
        for statement in statements:
            connection.execute(text(statement))


def _set_sqlite_timestamps(session, _flush_context, _instances):
    if session.bind.dialect.name != "sqlite":
        return
    now = datetime(2026, 11, 1, 9, 45)
    for instance in session.new.union(session.dirty):
        if hasattr(instance, "created_at") and instance.created_at is None:
            instance.created_at = now
        if hasattr(instance, "updated_at"):
            instance.updated_at = now


@pytest.mark.parametrize(
    ("fixed_now", "missing_status"),
    [
        (datetime(2026, 11, 1, 9, 30, 30), AttendanceStatus.ABSENT),
        (datetime(2026, 11, 1, 9, 45), AttendanceStatus.NEEDS_REVIEW),
    ],
)
def test_reconciliation_closes_and_finalizes_both_rounds_idempotently(
    fixed_now, missing_status
):
    engine = create_engine("sqlite://")
    _create_attendance_schema(engine)
    event.listen(Session, "before_flush", _set_sqlite_timestamps)
    session_end = datetime(2026, 11, 1, 9, 30)
    try:
        with Session(engine) as db:
            db.execute(text("""INSERT INTO attendance_sessions (
                attendance_session_id,class_section_id,session_code,schedule_id,session_date,
                scheduled_start_at,scheduled_end_at,opened_at,late_after_minutes,
                session_status,created_by,created_at
            ) VALUES (17,5,'DD-222222',NULL,'2026-11-01','2026-11-01 08:00:00',
                '2026-11-01 09:30:00','2026-11-01 08:00:00',15,'OPEN',2,
                '2026-11-01 08:00:00')"""))
            db.execute(text("""INSERT INTO enrollments (
                enrollment_id,student_id,class_section_id,enrollment_status
            ) VALUES (1,31,5,'REGISTERED'),(2,32,5,'REGISTERED')"""))
            db.execute(text("""INSERT INTO attendance_records (
                attendance_session_id,class_section_id,student_id,attendance_status,
                recognition_status,attendance_source,created_at,updated_at
            ) VALUES (17,5,31,'NEEDS_REVIEW','NOT_ATTEMPTED','SYSTEM',
                '2026-11-01 08:00:00','2026-11-01 08:00:00'),
                (17,5,32,'EXCUSED','MANUAL','MANUAL',
                '2026-11-01 08:00:00','2026-11-01 08:00:00')"""))
            db.execute(text("""INSERT INTO attendance_round_records (
                attendance_session_id,class_section_id,student_id,round_type,
                attendance_status,recognition_status,attendance_source,marked_at
            ) VALUES (17,5,31,'CHECK_IN','PRESENT','MATCHED','FACE',
                '2026-11-01 08:02:00')"""))
            db.commit()

            assert AttendanceService.reconcile_expired_sessions(db, fixed_now) == 1
            assert AttendanceService.reconcile_expired_sessions(db, fixed_now) == 0

            closed_session = db.query(AttendanceSession).filter(
                AttendanceSession.id == 17
            ).one()
            assert closed_session.session_status == SessionStatus.CLOSED
            assert closed_session.closed_at == session_end

            round_rows = db.query(AttendanceRoundRecord).filter(
                AttendanceRoundRecord.attendance_session_id == 17
            ).all()
            assert len(round_rows) == 4
            assert {
                (row.student_id, row.round_type, row.attendance_status)
                for row in round_rows
            } == {
                (31, AttendanceRoundType.CHECK_IN, AttendanceStatus.PRESENT),
                (31, AttendanceRoundType.CHECK_OUT, missing_status),
                (32, AttendanceRoundType.CHECK_IN, missing_status),
                (32, AttendanceRoundType.CHECK_OUT, missing_status),
            }
            summaries = {
                row.student_id: (row.attendance_status, row.attendance_source)
                for row in db.query(AttendanceRecord).filter_by(
                    attendance_session_id=17
                ).all()
            }
            assert summaries[31] == (AttendanceStatus.NEEDS_REVIEW, AttendanceSource.FACE)
            assert summaries[32] == (AttendanceStatus.EXCUSED, AttendanceSource.MANUAL)
            assert db.execute(text("SELECT COUNT(*) FROM audit_logs")).scalar_one() == 1
    finally:
        event.remove(Session, "before_flush", _set_sqlite_timestamps)
        engine.dispose()
