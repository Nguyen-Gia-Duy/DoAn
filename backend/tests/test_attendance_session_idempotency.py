from datetime import datetime, timedelta
from types import SimpleNamespace

import pytest
from fastapi import HTTPException
from sqlalchemy.exc import IntegrityError

from backend.app.models.attendance_session import SessionStatus
from backend.app.models.attendance_round_record import AttendanceRoundType
from backend.app.schemas.attendance import FaceCheckInRequest
from backend.app.services.attendance_service import AttendanceService


def test_open_session_reuse_preserves_opened_at_without_writes():
    opened_at = datetime(2026, 11, 1, 8, 0)
    session = SimpleNamespace(
        session_status=SessionStatus.OPEN,
        opened_at=opened_at,
    )
    db = SimpleNamespace(commit=lambda: pytest.fail("open session should not be rewritten"))

    result = AttendanceService._reuse_existing_session(db, session)

    assert result is session
    assert session.opened_at == opened_at


def test_scheduled_session_is_activated_once(monkeypatch):
    session = SimpleNamespace(
        session_status=SessionStatus.SCHEDULED,
        opened_at=None,
    )
    writes = []
    now = datetime(2026, 11, 1, 8, 0)
    monkeypatch.setattr(AttendanceService, "_server_now", staticmethod(lambda: now))
    monkeypatch.setattr(
        AttendanceService,
        "_ensure_absent_records",
        staticmethod(lambda _db, _session: writes.append("records")),
    )
    db = SimpleNamespace(
        commit=lambda: writes.append("commit"),
        refresh=lambda _session: writes.append("refresh"),
    )

    result = AttendanceService._reuse_existing_session(db, session)

    assert result is session
    assert session.session_status == SessionStatus.OPEN
    assert session.opened_at == now
    assert writes == ["records", "commit", "refresh"]


def test_round_windows_are_server_time_boundaries():
    session = SimpleNamespace(
        scheduled_start_at=datetime(2026, 11, 1, 8, 0),
        scheduled_end_at=datetime(2026, 11, 1, 9, 30),
    )
    windows = AttendanceService._round_windows(session)

    assert windows[AttendanceRoundType.CHECK_IN] == (
        session.scheduled_start_at,
        session.scheduled_start_at + timedelta(minutes=15),
    )
    assert windows[AttendanceRoundType.CHECK_OUT] == (
        session.scheduled_end_at - timedelta(minutes=15),
        session.scheduled_end_at,
    )
    assert AttendanceService._round_for_time(
        session, datetime(2026, 11, 1, 8, 5)
    ) == AttendanceRoundType.CHECK_IN
    assert AttendanceService._round_for_time(
        session, datetime(2026, 11, 1, 9, 25)
    ) == AttendanceRoundType.CHECK_OUT
    assert AttendanceService._round_for_time(
        session, datetime(2026, 11, 1, 8, 45)
    ) is None


def test_short_lesson_windows_do_not_overlap():
    session = SimpleNamespace(
        scheduled_start_at=datetime(2026, 11, 1, 8, 0),
        scheduled_end_at=datetime(2026, 11, 1, 8, 20),
    )
    windows = AttendanceService._round_windows(session)

    assert windows[AttendanceRoundType.CHECK_IN][1] == datetime(2026, 11, 1, 8, 10)
    assert windows[AttendanceRoundType.CHECK_OUT][0] == datetime(2026, 11, 1, 8, 10)


def test_expired_session_reconciliation_is_idempotent(monkeypatch):
    session = SimpleNamespace(
        id=17,
        scheduled_end_at=datetime(2026, 11, 1, 9, 30),
        session_status=SessionStatus.OPEN,
        closed_at=None,
    )
    added = []
    commits = []

    class Query:
        def filter(self, *_conditions):
            return self

        def order_by(self, *_columns):
            return self

        def with_for_update(self, **_kwargs):
            return self

        def all(self):
            return [session] if session.session_status == SessionStatus.OPEN else []

    class Database:
        def query(self, *_models):
            return Query()

        def add(self, item):
            added.append(item)

        def commit(self):
            commits.append(True)

    def finalize(_cls, _db, candidate, closed_at, **_kwargs):
        candidate.session_status = SessionStatus.CLOSED
        candidate.closed_at = closed_at

    monkeypatch.setattr(AttendanceService, "_finalize_session", classmethod(finalize))
    db = Database()
    fixed_now = datetime(2026, 11, 1, 9, 45)

    assert AttendanceService.reconcile_expired_sessions(db, fixed_now) == 1
    assert AttendanceService.reconcile_expired_sessions(db, fixed_now) == 0
    assert session.closed_at == session.scheduled_end_at
    assert len(commits) == 1
    assert len(added) == 1


@pytest.mark.parametrize("session_status", [SessionStatus.CLOSED, SessionStatus.CANCELLED])
def test_closed_or_cancelled_session_cannot_be_reopened(session_status):
    session = SimpleNamespace(session_status=session_status, opened_at=None)

    with pytest.raises(HTTPException) as error:
        AttendanceService._reuse_existing_session(SimpleNamespace(), session)

    assert error.value.status_code == 409


def test_only_named_schedule_date_unique_violation_is_reconciled():
    schedule_duplicate = IntegrityError(
        "INSERT",
        {},
        Exception(1062, "Duplicate entry for key 'uq_attendance_sessions_schedule_date'"),
    )
    record_duplicate = IntegrityError(
        "INSERT",
        {},
        Exception(1062, "Duplicate entry for key 'uq_attendance_records_session_student'"),
    )
    other_error = IntegrityError("INSERT", {}, Exception(1452, "foreign key failure"))

    assert AttendanceService._is_schedule_date_duplicate(schedule_duplicate)
    assert not AttendanceService._is_schedule_date_duplicate(record_duplicate)
    assert not AttendanceService._is_schedule_date_duplicate(other_error)


def test_session_code_format_is_valid_and_unambiguous(monkeypatch):
    class FakeQuery:
        def filter(self, condition):
            return self

        def first(self):
            return None

    db = SimpleNamespace(query=lambda *_args: FakeQuery())
    monkeypatch.setattr(
        "backend.app.services.attendance_service.secrets.choice",
        lambda _alphabet: "7",
    )

    assert AttendanceService._generate_session_code(db) == "DD-777777"


@pytest.mark.parametrize(
    "payload",
    [
        {
            "session_id": 12,
            "challenge_id": "2a17b73e-809c-4c0c-85cf-69a53c97b807",
            "challenge_frames": ["front", "left", "right"],
        },
        {
            "session_code": "DD-7K9M2Q",
            "challenge_id": "2a17b73e-809c-4c0c-85cf-69a53c97b807",
            "challenge_frames": ["front", "left", "right"],
        },
    ],
)
def test_face_check_in_accepts_one_session_identifier(payload):
    request = FaceCheckInRequest(**payload)

    assert (request.session_id is None) != (request.session_code is None)


@pytest.mark.parametrize(
    "payload",
    [
        {
            "challenge_id": "2a17b73e-809c-4c0c-85cf-69a53c97b807",
            "challenge_frames": ["front", "left", "right"],
        },
        {
            "session_id": 12,
            "session_code": "DD-7K9M2Q",
            "challenge_id": "2a17b73e-809c-4c0c-85cf-69a53c97b807",
            "challenge_frames": ["front", "left", "right"],
        },
        {
            "session_code": "DD-IO01AA",
            "challenge_id": "2a17b73e-809c-4c0c-85cf-69a53c97b807",
            "challenge_frames": ["front", "left", "right"],
        },
    ],
)
def test_face_check_in_rejects_missing_ambiguous_or_malformed_identifiers(payload):
    with pytest.raises(ValueError):
        FaceCheckInRequest(**payload)
