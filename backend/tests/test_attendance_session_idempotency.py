from datetime import date, datetime, timedelta, timezone
from types import SimpleNamespace

import pytest
from fastapi import HTTPException
from sqlalchemy.exc import IntegrityError

from backend.app.models.attendance_session import SessionStatus
from backend.app.models.attendance_round_record import AttendanceRoundType
from backend.app.models.attendance_record import AttendanceStatus
from backend.app.models.attendance_session import AttendanceSession
from backend.app.models.class_section import ClassSection
from backend.app.models.enrollment import Enrollment
from backend.app.models.face_profile import FaceProfile
from backend.app.models.subject import Subject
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
        late_after_minutes=0,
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
        late_after_minutes=0,
    )
    windows = AttendanceService._round_windows(session)

    assert windows[AttendanceRoundType.CHECK_IN][1] == datetime(2026, 11, 1, 8, 10)
    assert windows[AttendanceRoundType.CHECK_OUT][0] == datetime(2026, 11, 1, 8, 10)


def test_late_threshold_extends_check_in_window_without_overlapping_checkout():
    session = SimpleNamespace(
        scheduled_start_at=datetime(2026, 11, 1, 8, 0),
        scheduled_end_at=datetime(2026, 11, 1, 10, 0),
        late_after_minutes=20,
    )
    windows = AttendanceService._round_windows(session)

    assert windows[AttendanceRoundType.CHECK_IN] == (
        datetime(2026, 11, 1, 8, 0),
        datetime(2026, 11, 1, 8, 35),
    )
    assert windows[AttendanceRoundType.CHECK_OUT][0] == datetime(2026, 11, 1, 9, 45)
    assert AttendanceService._round_for_time(
        session, datetime(2026, 11, 1, 8, 30)
    ) == AttendanceRoundType.CHECK_IN


def test_late_cutoff_and_checkout_status_use_local_session_time():
    session = SimpleNamespace(
        scheduled_start_at=datetime(2026, 11, 1, 8, 0),
        late_after_minutes=10,
    )

    assert AttendanceService._attendance_status_for_round(
        session, AttendanceRoundType.CHECK_IN, datetime(2026, 11, 1, 8, 10)
    ) == AttendanceStatus.PRESENT
    assert AttendanceService._attendance_status_for_round(
        session, AttendanceRoundType.CHECK_IN, datetime(2026, 11, 1, 8, 10, 1)
    ) == AttendanceStatus.LATE
    assert AttendanceService._attendance_status_for_round(
        session, AttendanceRoundType.CHECK_OUT, datetime(2026, 11, 1, 8, 30)
    ) == AttendanceStatus.PRESENT


def test_timezone_aware_session_times_are_normalized_to_vietnam_time():
    utc_time = datetime(2026, 11, 1, 1, 0, tzinfo=timezone.utc)

    assert AttendanceService._local_naive(utc_time) == datetime(2026, 11, 1, 8, 0)


def test_late_threshold_window_allows_challenge_only_for_open_enrolled_session(monkeypatch):
    session = SimpleNamespace(
        id=17,
        class_section_id=5,
        session_code="DD-7K9M2Q",
        session_date=date(2026, 11, 1),
        session_status=SessionStatus.OPEN,
        scheduled_start_at=datetime(2026, 11, 1, 8, 0),
        scheduled_end_at=datetime(2026, 11, 1, 10, 0),
        late_after_minutes=20,
    )
    section = SimpleNamespace(section_code="CS-01", subject_id=9)
    subject = SimpleNamespace(subject_name="Kiểm thử")

    class Query:
        def __init__(self, model):
            self.model = model

        def filter(self, *_conditions):
            return self

        def first(self):
            if self.model is AttendanceSession:
                return session
            if self.model is ClassSection:
                return section
            if self.model is Subject:
                return subject
            return (1,)

        def all(self):
            return []

    db = SimpleNamespace(query=lambda model: Query(model))
    monkeypatch.setattr(
        AttendanceService, "_server_now",
        staticmethod(lambda: datetime(2026, 11, 1, 8, 30)),
    )
    issued = {}

    def issue(_db, _user_id, _purpose, **kwargs):
        issued.update(kwargs)
        return {"challenge_id": "challenge"}

    monkeypatch.setattr(
        "backend.app.services.attendance_service.face_challenge_service.issue",
        issue,
    )

    result = AttendanceService.create_face_challenge(db, 41, 12, "DD-7K9M2Q")

    assert result["challenge_id"] == "challenge"
    assert result["session"]["subject_name"] == "Kiểm thử"
    assert result["session"]["section_code"] == "CS-01"
    assert result["session"]["session_status"] == "OPEN"
    assert issued["attendance_session"] is session
    assert issued["round_type"] == AttendanceRoundType.CHECK_IN.value


def test_late_threshold_does_not_open_check_in_after_its_window(monkeypatch):
    session = SimpleNamespace(
        scheduled_start_at=datetime(2026, 11, 1, 8, 0),
        scheduled_end_at=datetime(2026, 11, 1, 10, 0),
        late_after_minutes=20,
    )
    assert AttendanceService._round_for_time(
        session, datetime(2026, 11, 1, 8, 36)
    ) is None


def test_out_of_window_returns_state_without_issuing_challenge(monkeypatch):
    session = SimpleNamespace(
        id=17,
        class_section_id=5,
        session_code="DD-7K9M2Q",
        session_date=date(2026, 11, 1),
        session_status=SessionStatus.OPEN,
        scheduled_start_at=datetime(2026, 11, 1, 8, 0),
        scheduled_end_at=datetime(2026, 11, 1, 10, 0),
        late_after_minutes=20,
    )
    section = SimpleNamespace(section_code="CS-01", subject_id=9)
    subject = SimpleNamespace(subject_name="Kiểm thử")
    round_records = [
        SimpleNamespace(
            round_type=AttendanceRoundType.CHECK_IN,
            marked_at=datetime(2026, 11, 1, 8, 30),
            attendance_status=AttendanceStatus.LATE,
        )
    ]

    class Query:
        def __init__(self, model):
            self.model = model

        def filter(self, *_conditions):
            return self

        def first(self):
            if self.model is AttendanceSession:
                return session
            if self.model is ClassSection:
                return section
            if self.model is Subject:
                return subject
            return (1,)

        def all(self):
            return round_records

    db = SimpleNamespace(query=lambda model: Query(model))
    monkeypatch.setattr(
        AttendanceService, "_server_now",
        staticmethod(lambda: datetime(2026, 11, 1, 9, 0)),
    )
    monkeypatch.setattr(
        "backend.app.services.attendance_service.face_challenge_service.issue",
        lambda *_args, **_kwargs: pytest.fail("challenge must not be issued outside the window"),
    )

    waiting = AttendanceService.create_face_challenge(db, 41, 12, "DD-7K9M2Q")
    assert waiting["attendance_state"] == "WAITING_FOR_CHECK_OUT"
    assert waiting["rounds"]["CHECK_IN"]["completed"] is True
    assert "challenge_id" not in waiting

    round_records.append(SimpleNamespace(
        round_type=AttendanceRoundType.CHECK_OUT,
        marked_at=datetime(2026, 11, 1, 9, 0),
        attendance_status=AttendanceStatus.PRESENT,
    ))
    completed = AttendanceService.create_face_challenge(db, 41, 12, "DD-7K9M2Q")
    assert completed["attendance_state"] == "ALL_ROUNDS_COMPLETED"
    assert "challenge_id" not in completed

    round_records.clear()
    monkeypatch.setattr(
        AttendanceService, "_server_now",
        staticmethod(lambda: datetime(2026, 11, 1, 8, 36)),
    )
    outside_window = AttendanceService.create_face_challenge(db, 41, 12, "DD-7K9M2Q")
    assert outside_window["attendance_state"] == "CHECK_IN_WINDOW_CLOSED"
    assert "challenge_id" not in outside_window

    session.session_status = SessionStatus.CLOSED
    monkeypatch.setattr(
        AttendanceService, "_server_now",
        staticmethod(lambda: datetime(2026, 11, 1, 8, 30)),
    )
    closed_session = AttendanceService.create_face_challenge(db, 41, 12, "DD-7K9M2Q")
    assert closed_session["attendance_state"] == "CHECK_IN_WINDOW_CLOSED"
    assert closed_session["session"]["session_status"] == "CLOSED"
    assert "challenge_id" not in closed_session


@pytest.mark.parametrize(
    ("now", "rounds", "expected_state", "expected_round"),
    [
        (datetime(2026, 11, 1, 7, 59), {}, "WAITING_FOR_CHECK_IN", None),
        (datetime(2026, 11, 1, 8, 10), {}, "READY_FOR_CHECK_IN", AttendanceRoundType.CHECK_IN),
        (datetime(2026, 11, 1, 8, 36), {}, "CHECK_IN_WINDOW_CLOSED", None),
        (
            datetime(2026, 11, 1, 9, 0),
            {AttendanceRoundType.CHECK_IN: SimpleNamespace(
                marked_at=datetime(2026, 11, 1, 8, 10),
                attendance_status=AttendanceStatus.PRESENT,
            )},
            "WAITING_FOR_CHECK_OUT",
            None,
        ),
        (
            datetime(2026, 11, 1, 9, 50),
            {AttendanceRoundType.CHECK_IN: SimpleNamespace(
                marked_at=datetime(2026, 11, 1, 8, 10),
                attendance_status=AttendanceStatus.PRESENT,
            )},
            "READY_FOR_CHECK_OUT",
            AttendanceRoundType.CHECK_OUT,
        ),
        (
            datetime(2026, 11, 1, 10, 1),
            {AttendanceRoundType.CHECK_IN: SimpleNamespace(
                marked_at=datetime(2026, 11, 1, 8, 10),
                attendance_status=AttendanceStatus.PRESENT,
            )},
            "CHECK_OUT_WINDOW_CLOSED",
            None,
        ),
        (
            datetime(2026, 11, 1, 9, 50),
            {
                AttendanceRoundType.CHECK_IN: SimpleNamespace(
                    marked_at=datetime(2026, 11, 1, 8, 10),
                    attendance_status=AttendanceStatus.PRESENT,
                ),
                AttendanceRoundType.CHECK_OUT: SimpleNamespace(
                    marked_at=datetime(2026, 11, 1, 9, 50),
                    attendance_status=AttendanceStatus.PRESENT,
                ),
            },
            "ALL_ROUNDS_COMPLETED",
            None,
        ),
    ],
)
def test_attendance_progress_state_covers_both_round_windows(
    now, rounds, expected_state, expected_round
):
    session = SimpleNamespace(
        scheduled_start_at=datetime(2026, 11, 1, 8, 0),
        scheduled_end_at=datetime(2026, 11, 1, 10, 0),
        late_after_minutes=20,
    )

    state, round_type = AttendanceService._attendance_progress_state(
        session, rounds, now
    )

    assert state == expected_state
    assert round_type == expected_round


def test_checkout_requires_a_successful_check_in_round():
    with pytest.raises(HTTPException) as missing_check_in:
        AttendanceService._require_valid_check_in_for_checkout(
            AttendanceRoundType.CHECK_OUT,
            None,
        )
    assert missing_check_in.value.status_code == 409

    incomplete_check_in = SimpleNamespace(
        marked_at=None,
        attendance_status=AttendanceStatus.ABSENT,
    )
    with pytest.raises(HTTPException) as invalid_check_in:
        AttendanceService._require_valid_check_in_for_checkout(
            AttendanceRoundType.CHECK_OUT,
            incomplete_check_in,
        )
    assert invalid_check_in.value.status_code == 409

    valid_check_in = SimpleNamespace(
        marked_at=datetime(2026, 11, 1, 8, 10),
        attendance_status=AttendanceStatus.PRESENT,
    )
    AttendanceService._require_valid_check_in_for_checkout(
        AttendanceRoundType.CHECK_OUT,
        valid_check_in,
    )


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
