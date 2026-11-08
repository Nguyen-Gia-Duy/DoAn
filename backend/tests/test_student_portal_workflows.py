import hashlib
from datetime import date, datetime, time, timedelta

import pytest
from fastapi import HTTPException
from sqlalchemy import create_engine, event
from sqlalchemy.dialects.mysql import BIGINT
from sqlalchemy.ext.compiler import compiles
from sqlalchemy.orm import Session
from sqlalchemy.sql.functions import Function

import backend.app.models
from backend.app.core.database import Base
from backend.app.models.administrative_class import AdministrativeClass
from backend.app.models.attendance_record import (
    AttendanceRecord,
    AttendanceSource,
    AttendanceStatus,
)
from backend.app.models.attendance_review_request import (
    AttendanceReviewRequest,
    AttendanceReviewStatus,
)
from backend.app.models.attendance_round_record import (
    AttendanceRoundRecord,
    AttendanceRoundType,
)
from backend.app.models.attendance_session import AttendanceSession, SessionStatus
from backend.app.models.class_section import ClassSection
from backend.app.models.classroom import Classroom
from backend.app.models.department import Department
from backend.app.models.enrollment import Enrollment
from backend.app.models.lecturer import Lecturer
from backend.app.models.schedule import Schedule
from backend.app.models.semester import Semester, SemesterStatus
from backend.app.models.student import Student
from backend.app.models.subject import Subject
from backend.app.models.user import AccountStatus, User
from backend.app.models.user_session import UserSession
from backend.app.core.security import get_password_hash, verify_password
from backend.app.schemas.auth import ChangePasswordRequest
from backend.app.schemas.attendance_review import (
    AttendanceReviewCreate,
    AttendanceReviewDecision,
)
from backend.app.services.attendance_review_service import attendance_review_service
from backend.app.services.student_portal_service import student_portal_service
from backend.app.services.auth_service import AuthService
from backend.app.services.dashboard_service import DashboardService


@compiles(BIGINT, "sqlite")
def compile_mysql_bigint_as_sqlite_integer(type_, compiler, **kwargs):
    return "INTEGER"


@compiles(Function, "sqlite")
def compile_mysql_timestamp_as_sqlite(element, compiler, **kwargs):
    if element.name.lower() == "current_timestamp":
        return "CURRENT_TIMESTAMP"
    return compiler.visit_function(element, **kwargs)


@event.listens_for(Session, "before_flush")
def set_sqlite_timestamps(session, _flush_context, _instances):
    if session.bind.dialect.name != "sqlite":
        return
    now = datetime(2026, 11, 1, 10, 0)
    for instance in session.new.union(session.dirty):
        for field in ("created_at", "updated_at"):
            if hasattr(instance, field) and getattr(instance, field) is None:
                setattr(instance, field, now)


@pytest.fixture
def portal_db():
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    with Session(engine) as db:
        department = Department(
            department_code="PORTAL",
            department_name="Portal Department",
        )
        db.add(department)
        db.flush()
        admin_class = AdministrativeClass(
            class_code="PORTAL-01",
            class_name="Portal Class",
            department_id=department.id,
        )
        semester = Semester(
            semester_code="2026-FALL",
            semester_name="Fall 2026",
            start_date=date(2026, 9, 1),
            end_date=date(2027, 1, 31),
            semester_status=SemesterStatus.ACTIVE,
        )
        lecturer_user = User(
            email="lecturer@example.test",
            password_hash=get_password_hash("test-password"),
            display_name="Assigned Lecturer",
            account_status=AccountStatus.ACTIVE,
        )
        other_lecturer_user = User(
            email="other@example.test",
            password_hash=get_password_hash("test-password"),
            display_name="Other Lecturer",
            account_status=AccountStatus.ACTIVE,
        )
        student_user = User(
            email="student@example.test",
            password_hash=get_password_hash("test-password"),
            display_name="Portal Student",
            account_status=AccountStatus.ACTIVE,
        )
        other_student_user = User(
            email="other-student@example.test",
            password_hash=get_password_hash("test-password"),
            display_name="Other Student",
            account_status=AccountStatus.ACTIVE,
        )
        db.add_all([
            admin_class, semester, lecturer_user, other_lecturer_user,
            student_user, other_student_user,
        ])
        db.flush()

        lecturer = Lecturer(
            user_id=lecturer_user.user_id,
            lecturer_code="L001",
            department_id=department.id,
        )
        other_lecturer = Lecturer(
            user_id=other_lecturer_user.user_id,
            lecturer_code="L002",
            department_id=department.id,
        )
        student = Student(
            user_id=student_user.user_id,
            student_code="S001",
            administrative_class_id=admin_class.id,
        )
        other_student = Student(
            user_id=other_student_user.user_id,
            student_code="S002",
            administrative_class_id=admin_class.id,
        )
        subject = Subject(
            subject_code="IT100",
            subject_name="Portal Subject",
            credits=3,
        )
        classroom = Classroom(
            campus_code="MAIN",
            building_code="A",
            room_code="101",
            capacity=40,
        )
        db.add_all([lecturer, other_lecturer, student, other_student, subject, classroom])
        db.flush()

        section = ClassSection(
            section_code="IT100-01",
            subject_id=subject.id,
            semester_id=semester.id,
            lecturer_id=lecturer.id,
            max_capacity=30,
        )
        db.add(section)
        db.flush()
        schedule = Schedule(
            class_section_id=section.id,
            classroom_id=classroom.id,
            weekday=1,
            starts_at=time(9, 0),
            ends_at=time(10, 0),
            effective_from=date(2026, 9, 1),
            effective_until=date(2027, 1, 31),
        )
        enrollment = Enrollment(student_id=student.id, class_section_id=section.id)
        other_enrollment = Enrollment(
            student_id=other_student.id,
            class_section_id=section.id,
        )
        db.add_all([schedule, enrollment, other_enrollment])
        db.flush()

        attendance_session = AttendanceSession(
            class_section_id=section.id,
            session_code="DD-ABC234",
            schedule_id=schedule.id,
            session_date=date(2026, 11, 1),
            scheduled_start_at=datetime(2026, 11, 1, 9, 0),
            scheduled_end_at=datetime(2026, 11, 1, 10, 0),
            opened_at=datetime(2026, 11, 1, 9, 0),
            closed_at=datetime(2026, 11, 1, 10, 0),
            late_after_minutes=10,
            session_status=SessionStatus.CLOSED,
            created_by=lecturer_user.user_id,
        )
        db.add(attendance_session)
        db.flush()
        record = AttendanceRecord(
            attendance_session_id=attendance_session.id,
            class_section_id=section.id,
            student_id=student.id,
            attendance_status=AttendanceStatus.NEEDS_REVIEW,
            attendance_source=AttendanceSource.SYSTEM,
        )
        db.add(record)
        db.flush()
        db.add(AttendanceRoundRecord(
            attendance_session_id=attendance_session.id,
            class_section_id=section.id,
            student_id=student.id,
            round_type=AttendanceRoundType.CHECK_IN,
            attendance_status=AttendanceStatus.NEEDS_REVIEW,
            attendance_source=AttendanceSource.SYSTEM,
        ))
        db.commit()
        yield {
            "db": db,
            "student": student,
            "other_student": other_student,
            "lecturer": lecturer,
            "other_lecturer": other_lecturer,
            "record": record,
            "section": section,
        }
    Base.metadata.drop_all(engine)
    engine.dispose()


def test_student_portal_lists_only_own_enrollment_and_schedule(portal_db):
    db = portal_db["db"]
    student = portal_db["student"]

    courses = student_portal_service.get_courses(db, student)
    schedule = student_portal_service.get_schedule(db, student)

    assert len(courses) == 1
    assert courses[0]["section_code"] == "IT100-01"
    assert courses[0]["enrollment_status"] == "REGISTERED"
    assert len(schedule) == 1
    assert schedule[0]["subject_name"] == "Portal Subject"
    assert schedule[0]["room"] == "101 (A)"


def test_student_session_picker_returns_code_and_server_selected_round(portal_db):
    session = portal_db["db"].query(AttendanceSession).one()
    session.session_status = SessionStatus.OPEN
    portal_db["db"].commit()

    sessions = student_portal_service.get_attendance_sessions(
        portal_db["db"],
        portal_db["student"],
        now=datetime(2026, 11, 1, 9, 5),
    )

    assert len(sessions) == 1
    assert sessions[0]["session_code"] == "DD-ABC234"
    assert sessions[0]["current_round"] == "CHECK_IN"
    assert "id" not in sessions[0]


def test_student_dashboard_filters_by_semester_and_returns_no_data_as_none(portal_db):
    db = portal_db["db"]
    student = portal_db["student"]
    semester_id = portal_db["section"].semester_id

    dashboard = DashboardService.get_student_dashboard(
        db,
        student.id,
        semester_id=semester_id,
    )
    assert dashboard["selected_semester_id"] == semester_id
    assert dashboard["enrolled_courses_count"] == 1
    assert dashboard["attendance_rate"] == 0.0
    assert len(dashboard["recent_attendance_history"]) == 1

    session = db.query(AttendanceSession).one()
    session.session_status = SessionStatus.OPEN
    db.commit()
    no_finalized_data = DashboardService.get_student_dashboard(
        db,
        student.id,
        semester_id=semester_id,
    )
    assert no_finalized_data["attendance_rate"] is None


def test_review_request_is_private_and_duplicate_pending_is_rejected(portal_db):
    db = portal_db["db"]
    student = portal_db["student"]
    record = portal_db["record"]
    request_data = AttendanceReviewCreate(
        attendance_record_id=record.id,
        round_type="CHECK_IN",
        reason="The recorded status does not match the evidence.",
    )

    result = attendance_review_service.create_request(db, student, request_data)
    assert result["request_status"] == AttendanceReviewStatus.PENDING.value
    assert len(attendance_review_service.get_requests(db, student_id=student.id)) == 1
    assert attendance_review_service.get_requests(
        db, student_id=portal_db["other_student"].id
    ) == []

    with pytest.raises(HTTPException) as duplicate:
        attendance_review_service.create_request(db, student, request_data)
    assert duplicate.value.status_code == 409

    with pytest.raises(HTTPException) as foreign_record:
        attendance_review_service.create_request(
            db,
            portal_db["other_student"],
            request_data,
        )
    assert foreign_record.value.status_code == 404


def test_only_assigned_lecturer_can_decide_and_decision_updates_audit_atomically(portal_db):
    db = portal_db["db"]
    student_user = portal_db["student"].user
    record = portal_db["record"]
    request = attendance_review_service.create_request(
        db,
        portal_db["student"],
        AttendanceReviewCreate(
            attendance_record_id=record.id,
            round_type="CHECK_IN",
            reason="Please review this check-in result.",
        ),
    )
    decision = AttendanceReviewDecision(
        request_status="ACCEPTED",
        response="Evidence reviewed; status corrected.",
        new_status="PRESENT",
    )

    with pytest.raises(HTTPException) as denied:
        attendance_review_service.decide(
            db,
            request["id"],
            portal_db["other_lecturer"].user,
            decision,
            lecturer_id=portal_db["other_lecturer"].id,
        )
    assert denied.value.status_code == 403

    result = attendance_review_service.decide(
        db,
        request["id"],
        portal_db["lecturer"].user,
        decision,
        lecturer_id=portal_db["lecturer"].id,
    )
    db.refresh(record)
    assert result["request_status"] == "ACCEPTED"
    assert result["before_status"] == "NEEDS_REVIEW"
    assert result["after_status"] == "PRESENT"
    assert record.attendance_status == AttendanceStatus.NEEDS_REVIEW
    updated_round = db.query(AttendanceRoundRecord).filter_by(
        attendance_session_id=record.attendance_session_id,
        student_id=record.student_id,
        round_type=AttendanceRoundType.CHECK_IN,
    ).one()
    assert updated_round.attendance_status == AttendanceStatus.PRESENT
    assert updated_round.updated_by == portal_db["lecturer"].user_id
    assert db.query(AttendanceReviewRequest).filter(
        AttendanceReviewRequest.request_status == AttendanceReviewStatus.PENDING
    ).count() == 0
    audit_actions = [
        row.action
        for row in db.query(backend.app.models.AuditLog).all()
    ]
    assert "ATTENDANCE_REVIEW_ACCEPTED" in audit_actions
    assert student_user.student.id == portal_db["student"].id


def test_change_password_checks_old_password_and_revokes_other_sessions(portal_db):
    db = portal_db["db"]
    user = portal_db["student"].user
    now = datetime(2026, 11, 1, 10, 0)
    current_token = "current-session-token"
    other_token = "other-session-token"
    current_session = UserSession(
        user_id=user.user_id,
        token_hash=hashlib.sha256(current_token.encode()).hexdigest(),
        created_at=now,
        expires_at=now + timedelta(hours=1),
    )
    other_session = UserSession(
        user_id=user.user_id,
        token_hash=hashlib.sha256(other_token.encode()).hexdigest(),
        created_at=now,
        expires_at=now + timedelta(hours=1),
    )
    db.add_all([current_session, other_session])
    db.commit()
    old_hash = user.password_hash

    with pytest.raises(HTTPException) as wrong_password:
        AuthService.change_password(
            db,
            user,
            ChangePasswordRequest(
                old_password="incorrect-password",
                new_password="new-password-123",
            ),
            current_token,
        )
    assert wrong_password.value.status_code == 400
    assert user.password_hash == old_hash

    AuthService.change_password(
        db,
        user,
        ChangePasswordRequest(
            old_password="test-password",
            new_password="new-password-123",
        ),
        current_token,
    )
    db.refresh(current_session)
    db.refresh(other_session)
    assert verify_password("new-password-123", user.password_hash)
    assert current_session.revoked_at is None
    assert other_session.revoked_at is not None
