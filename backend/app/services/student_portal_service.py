from datetime import date, datetime
from typing import Any
from zoneinfo import ZoneInfo

from sqlalchemy.orm import Session

from backend.app.models.class_section import ClassSection
from backend.app.models.classroom import Classroom
from backend.app.models.attendance_session import AttendanceSession, SessionStatus
from backend.app.models.enrollment import Enrollment, EnrollmentStatus
from backend.app.models.lecturer import Lecturer
from backend.app.models.schedule import Schedule
from backend.app.models.semester import Semester
from backend.app.models.student import Student
from backend.app.models.subject import Subject
from backend.app.models.user import User


class StudentPortalService:
    @staticmethod
    def get_attendance_sessions(
        db: Session,
        student: Student,
        now: datetime | None = None,
    ) -> list[dict[str, Any]]:
        server_now = now or datetime.now(ZoneInfo("Asia/Ho_Chi_Minh")).replace(tzinfo=None)
        rows = (
            db.query(
                AttendanceSession,
                ClassSection.section_code,
                Subject.subject_name,
                User.full_name,
                Classroom.room_code,
                Classroom.building_code,
            )
            .join(ClassSection, AttendanceSession.class_section_id == ClassSection.id)
            .join(Enrollment, Enrollment.class_section_id == ClassSection.id)
            .join(Subject, ClassSection.subject_id == Subject.id)
            .join(Lecturer, ClassSection.lecturer_id == Lecturer.id)
            .join(User, Lecturer.user_id == User.id)
            .outerjoin(Schedule, AttendanceSession.schedule_id == Schedule.id)
            .outerjoin(Classroom, Schedule.classroom_id == Classroom.id)
            .filter(
                Enrollment.student_id == student.id,
                Enrollment.enrollment_status == EnrollmentStatus.REGISTERED,
                AttendanceSession.session_status == SessionStatus.OPEN,
            )
            .order_by(AttendanceSession.scheduled_start_at)
            .all()
        )
        from backend.app.services.attendance_service import AttendanceService

        results = []
        for session, section_code, subject_name, lecturer_name, room_code, building_code in rows:
            windows = AttendanceService._round_windows(session)
            active_round = next(
                (
                    round_type.value
                    for round_type, (opens_at, closes_at) in windows.items()
                    if opens_at <= server_now <= closes_at
                ),
                None,
            )
            results.append({
                "session_code": session.session_code,
                "section_code": section_code,
                "subject_name": subject_name,
                "lecturer_name": lecturer_name,
                "session_date": session.session_date.isoformat(),
                "room": f"{room_code} ({building_code})" if room_code else None,
                "scheduled_start_at": session.scheduled_start_at.isoformat(),
                "scheduled_end_at": session.scheduled_end_at.isoformat(),
                "current_round": active_round,
                "round_windows": {
                    round_type.value: {
                        "opens_at": opens_at.isoformat(),
                        "closes_at": closes_at.isoformat(),
                    }
                    for round_type, (opens_at, closes_at) in windows.items()
                },
            })
        return results

    @staticmethod
    def get_courses(db: Session, student: Student) -> list[dict[str, Any]]:
        rows = (
            db.query(
                Enrollment,
                ClassSection,
                Subject,
                Semester,
                User,
            )
            .join(ClassSection, Enrollment.class_section_id == ClassSection.id)
            .join(Subject, ClassSection.subject_id == Subject.id)
            .join(Semester, ClassSection.semester_id == Semester.id)
            .join(Lecturer, ClassSection.lecturer_id == Lecturer.id)
            .join(User, Lecturer.user_id == User.id)
            .filter(Enrollment.student_id == student.id)
            .order_by(Semester.start_date.desc(), Subject.subject_code, ClassSection.section_code)
            .all()
        )
        return [
            {
                "enrollment_id": enrollment.id,
                "class_section_id": section.id,
                "section_code": section.section_code,
                "subject_code": subject.subject_code,
                "subject_name": subject.subject_name,
                "semester_id": semester.id,
                "semester_code": semester.semester_code,
                "semester_name": semester.semester_name,
                "lecturer_name": lecturer_user.full_name,
                "enrollment_status": enrollment.enrollment_status.value,
                "section_status": section.status.value,
                "schedule_count": len(section.schedules),
            }
            for enrollment, section, subject, semester, lecturer_user in rows
        ]

    @staticmethod
    def get_schedule(
        db: Session,
        student: Student,
        date_from: date | None = None,
        date_until: date | None = None,
    ) -> list[dict[str, Any]]:
        query = (
            db.query(
                Schedule,
                ClassSection.section_code,
                Subject.subject_code,
                Subject.subject_name,
                Semester.semester_name,
                User.full_name,
                Classroom.room_code,
                Classroom.building_code,
            )
            .join(ClassSection, Schedule.class_section_id == ClassSection.id)
            .join(Enrollment, Enrollment.class_section_id == ClassSection.id)
            .join(Subject, ClassSection.subject_id == Subject.id)
            .join(Semester, ClassSection.semester_id == Semester.id)
            .join(Lecturer, ClassSection.lecturer_id == Lecturer.id)
            .join(User, Lecturer.user_id == User.id)
            .join(Classroom, Schedule.classroom_id == Classroom.id)
            .filter(
                Enrollment.student_id == student.id,
                Enrollment.enrollment_status == EnrollmentStatus.REGISTERED,
            )
        )
        if date_from is not None:
            query = query.filter(Schedule.effective_until.is_(None) | (Schedule.effective_until >= date_from))
        if date_until is not None:
            query = query.filter(Schedule.effective_from <= date_until)

        return [
            {
                "schedule_id": schedule.id,
                "class_section_id": schedule.class_section_id,
                "section_code": section_code,
                "subject_code": subject_code,
                "subject_name": subject_name,
                "semester_name": semester_name,
                "lecturer_name": lecturer_name,
                "room": f"{room_code} ({building_code})",
                "weekday": schedule.weekday,
                "starts_at": schedule.starts_at.strftime("%H:%M"),
                "ends_at": schedule.ends_at.strftime("%H:%M"),
                "effective_from": schedule.effective_from.isoformat(),
                "effective_until": schedule.effective_until.isoformat() if schedule.effective_until else None,
                "schedule_status": schedule.schedule_status.value,
            }
            for (
                schedule,
                section_code,
                subject_code,
                subject_name,
                semester_name,
                lecturer_name,
                room_code,
                building_code,
            ) in query.order_by(Schedule.weekday, Schedule.starts_at).all()
        ]


student_portal_service = StudentPortalService()
