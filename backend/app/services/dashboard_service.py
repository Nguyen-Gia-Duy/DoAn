from datetime import datetime, date, timedelta
from zoneinfo import ZoneInfo
from typing import Dict, Any, List
from sqlalchemy.orm import Session
from sqlalchemy import func, or_
from backend.app.models.student import Student
from backend.app.models.lecturer import Lecturer
from backend.app.models.department import Department
from backend.app.models.class_section import ClassSection
from backend.app.models.subject import Subject
from backend.app.models.classroom import Classroom
from backend.app.models.schedule import Schedule, ScheduleStatus
from backend.app.models.attendance_session import AttendanceSession, SessionStatus
from backend.app.models.attendance_record import AttendanceRecord, AttendanceStatus
from backend.app.models.recognition_attempt import RecognitionAttempt, RecognitionOutcome
from backend.app.models.audit_log import AuditLog
from backend.app.models.enrollment import Enrollment, EnrollmentStatus
from backend.app.models.user import User
from backend.app.models.face_profile import FaceProfileStatus
from backend.app.models.semester import Semester

class DashboardService:

    @staticmethod
    def get_admin_dashboard(db: Session) -> Dict[str, Any]:
        total_students = db.query(func.count(Student.id)).scalar() or 0
        total_lecturers = db.query(func.count(Lecturer.id)).scalar() or 0
        total_departments = db.query(func.count(Department.id)).scalar() or 0
        total_class_sections = db.query(func.count(ClassSection.id)).scalar() or 0
        total_subjects = db.query(func.count(Subject.id)).scalar() or 0
        total_sessions = db.query(func.count(AttendanceSession.id)).filter(
            AttendanceSession.session_status != SessionStatus.CANCELLED
        ).scalar() or 0

        # Thống kê điểm danh (loại bỏ các phiên bị CANCELLED)
        total_records = (
            db.query(func.count(AttendanceRecord.id))
            .join(AttendanceSession, AttendanceRecord.attendance_session_id == AttendanceSession.id)
            .filter(AttendanceSession.session_status != SessionStatus.CANCELLED)
            .scalar() or 0
        )
        present_count = (
            db.query(func.count(AttendanceRecord.id))
            .join(AttendanceSession, AttendanceRecord.attendance_session_id == AttendanceSession.id)
            .filter(
                AttendanceSession.session_status != SessionStatus.CANCELLED,
                AttendanceRecord.attendance_status == AttendanceStatus.PRESENT
            )
            .scalar() or 0
        )
        late_count = (
            db.query(func.count(AttendanceRecord.id))
            .join(AttendanceSession, AttendanceRecord.attendance_session_id == AttendanceSession.id)
            .filter(
                AttendanceSession.session_status != SessionStatus.CANCELLED,
                AttendanceRecord.attendance_status == AttendanceStatus.LATE
            )
            .scalar() or 0
        )
        absent_count = (
            db.query(func.count(AttendanceRecord.id))
            .join(AttendanceSession, AttendanceRecord.attendance_session_id == AttendanceSession.id)
            .filter(
                AttendanceSession.session_status != SessionStatus.CANCELLED,
                AttendanceRecord.attendance_status == AttendanceStatus.ABSENT
            )
            .scalar() or 0
        )
        attendance_rate = round(((present_count + late_count) / total_records * 100.0), 1) if total_records > 0 else 0.0

        # Thất bại nhận diện
        failed_attempts = db.query(func.count(RecognitionAttempt.id)).filter(
            RecognitionAttempt.outcome != RecognitionOutcome.MATCHED
        ).scalar() or 0

        today = date.today()
        today_sessions = db.query(func.count(AttendanceSession.id)).filter(
            AttendanceSession.session_date == today,
            AttendanceSession.session_status != SessionStatus.CANCELLED
        ).scalar() or 0

        # Biểu đồ xu hướng điểm danh 7 ngày qua
        trends = []
        for i in range(6, -1, -1):
            target_date = today - timedelta(days=i)
            day_str = target_date.strftime("%d/%m")
            p_day = (
                db.query(func.count(AttendanceRecord.id))
                .join(AttendanceSession, AttendanceRecord.attendance_session_id == AttendanceSession.id)
                .filter(
                    AttendanceSession.session_date == target_date,
                    AttendanceSession.session_status != SessionStatus.CANCELLED,
                    AttendanceRecord.attendance_status == AttendanceStatus.PRESENT
                )
                .scalar() or 0
            )
            l_day = (
                db.query(func.count(AttendanceRecord.id))
                .join(AttendanceSession, AttendanceRecord.attendance_session_id == AttendanceSession.id)
                .filter(
                    AttendanceSession.session_date == target_date,
                    AttendanceSession.session_status != SessionStatus.CANCELLED,
                    AttendanceRecord.attendance_status == AttendanceStatus.LATE
                )
                .scalar() or 0
            )
            a_day = (
                db.query(func.count(AttendanceRecord.id))
                .join(AttendanceSession, AttendanceRecord.attendance_session_id == AttendanceSession.id)
                .filter(
                    AttendanceSession.session_date == target_date,
                    AttendanceSession.session_status != SessionStatus.CANCELLED,
                    AttendanceRecord.attendance_status == AttendanceStatus.ABSENT
                )
                .scalar() or 0
            )
            trends.append({
                "date": day_str,
                "present": p_day,
                "late": l_day,
                "absent": a_day
            })

        # Hoạt động gần đây
        recent_logs = (
            db.query(AuditLog, User.full_name)
            .outerjoin(User, AuditLog.user_id == User.id)
            .order_by(AuditLog.id.desc())
            .limit(10)
            .all()
        )
        activities = []
        for log, full_name in recent_logs:
            activities.append({
                "id": log.id,
                "action": log.action,
                "user_name": full_name or "Hệ thống",
                "entity_type": log.entity_type,
                "created_at": log.created_at.strftime("%H:%M %d/%m/%Y")
            })

        return {
            "total_students": total_students,
            "total_lecturers": total_lecturers,
            "total_departments": total_departments,
            "total_class_sections": total_class_sections,
            "total_subjects": total_subjects,
            "total_attendance_sessions": total_sessions,
            "overall_attendance_rate": attendance_rate,
            "today_sessions_count": today_sessions,
            "late_count": late_count,
            "absent_count": absent_count,
            "failed_attempts_count": failed_attempts,
            "attendance_trends": trends,
            "recent_activities": activities
        }

    @staticmethod
    def get_lecturer_dashboard(db: Session, lecturer_id: int) -> Dict[str, Any]:
        sections_count = db.query(func.count(ClassSection.id)).filter(ClassSection.lecturer_id == lecturer_id).scalar() or 0
        total_students = (
            db.query(func.count(Enrollment.id))
            .join(ClassSection, Enrollment.class_section_id == ClassSection.id)
            .filter(ClassSection.lecturer_id == lecturer_id, Enrollment.enrollment_status == EnrollmentStatus.REGISTERED)
            .scalar() or 0
        )
        active_sessions = db.query(func.count(AttendanceSession.id)).join(
            ClassSection, AttendanceSession.class_section_id == ClassSection.id
        ).filter(
            ClassSection.lecturer_id == lecturer_id,
            AttendanceSession.session_status == SessionStatus.OPEN
        ).scalar() or 0

        # Tỷ lệ chuyên cần (loại trừ các phiên CANCELLED)
        present = (
            db.query(func.count(AttendanceRecord.id))
            .join(AttendanceSession, AttendanceRecord.attendance_session_id == AttendanceSession.id)
            .join(ClassSection, AttendanceSession.class_section_id == ClassSection.id)
            .filter(
                ClassSection.lecturer_id == lecturer_id,
                AttendanceSession.session_status != SessionStatus.CANCELLED,
                AttendanceRecord.attendance_status.in_([AttendanceStatus.PRESENT, AttendanceStatus.LATE])
            )
            .scalar() or 0
        )
        total_recs = (
            db.query(func.count(AttendanceRecord.id))
            .join(AttendanceSession, AttendanceRecord.attendance_session_id == AttendanceSession.id)
            .join(ClassSection, AttendanceSession.class_section_id == ClassSection.id)
            .filter(
                ClassSection.lecturer_id == lecturer_id,
                AttendanceSession.session_status != SessionStatus.CANCELLED
            )
            .scalar() or 0
        )
        rate = round((present / total_recs * 100.0), 1) if total_recs > 0 else 0.0

        # Các phiên gần đây
        recent_sessions = (
            db.query(AttendanceSession, ClassSection.section_code, Subject.subject_name)
            .join(ClassSection, AttendanceSession.class_section_id == ClassSection.id)
            .join(Subject, ClassSection.subject_id == Subject.id)
            .filter(ClassSection.lecturer_id == lecturer_id)
            .order_by(AttendanceSession.id.desc())
            .limit(5)
            .all()
        )
        sessions_list = []
        for s, sec_code, sub_name in recent_sessions:
            sessions_list.append({
                "id": s.id,
                "scheduled_start_at": s.scheduled_start_at.isoformat(),
                "scheduled_end_at": s.scheduled_end_at.isoformat(),
                "section_code": sec_code,
                "subject_name": sub_name,
                "session_date": s.session_date.strftime("%d/%m/%Y"),
                "status": s.session_status.value
            })

        # Lịch dạy sắp tới trong tuần
        today = date.today()
        upcoming_schedules = (
            db.query(Schedule, ClassSection.section_code, Subject.subject_name, Classroom.room_code, Classroom.building_code)
            .join(ClassSection, Schedule.class_section_id == ClassSection.id)
            .join(Subject, ClassSection.subject_id == Subject.id)
            .join(Classroom, Schedule.classroom_id == Classroom.id)
            .filter(
                ClassSection.lecturer_id == lecturer_id,
                Schedule.schedule_status == ScheduleStatus.ACTIVE,
                Schedule.effective_from <= today + timedelta(days=7),
                or_(Schedule.effective_until.is_(None), Schedule.effective_until >= today)
            )
            .order_by(Schedule.weekday, Schedule.starts_at)
            .limit(8)
            .all()
        )
        upcoming_list = []
        for sch, sec_code, sub_name, room_code, bld_code in upcoming_schedules:
            upcoming_list.append({
                "id": sch.id,
                "section_code": sec_code,
                "subject_name": sub_name,
                "room": f"{room_code} ({bld_code})",
                "weekday": sch.weekday,
                "starts_at": sch.starts_at.strftime("%H:%M"),
                "ends_at": sch.ends_at.strftime("%H:%M"),
            })

        return {
            "assigned_sections_count": sections_count,
            "total_students": total_students,
            "active_sessions_count": active_sessions,
            "average_attendance_rate": rate,
            "upcoming_schedules": upcoming_list,
            "recent_sessions": sessions_list
        }

    @staticmethod
    def get_student_dashboard(
        db: Session,
        student_id: int,
        semester_id: int | None = None,
    ) -> Dict[str, Any]:
        student = db.query(Student).filter(Student.id == student_id).first()
        if not student:
            return {}

        semesters = [
            {
                "id": semester.id,
                "semester_code": semester.semester_code,
                "semester_name": semester.semester_name,
            }
            for semester in db.query(Semester).order_by(Semester.start_date.desc()).all()
        ]
        if semester_id is not None and not any(
            semester["id"] == semester_id for semester in semesters
        ):
            from fastapi import HTTPException
            raise HTTPException(status_code=404, detail="Học kỳ không tồn tại.")

        enrollment_query = db.query(func.count(Enrollment.id)).join(
            ClassSection, Enrollment.class_section_id == ClassSection.id
        ).filter(
            Enrollment.student_id == student_id,
            Enrollment.enrollment_status == EnrollmentStatus.REGISTERED
        )
        if semester_id is not None:
            enrollment_query = enrollment_query.filter(ClassSection.semester_id == semester_id)
        enrolled_count = enrollment_query.scalar() or 0

        attendance_query = (
            db.query(func.count(AttendanceRecord.id))
            .join(AttendanceSession, AttendanceRecord.attendance_session_id == AttendanceSession.id)
            .join(ClassSection, AttendanceSession.class_section_id == ClassSection.id)
            .filter(
                AttendanceRecord.student_id == student_id,
                AttendanceSession.session_status == SessionStatus.CLOSED,
            )
        )
        total_query = (
            db.query(func.count(AttendanceRecord.id))
            .join(AttendanceSession, AttendanceRecord.attendance_session_id == AttendanceSession.id)
            .join(ClassSection, AttendanceSession.class_section_id == ClassSection.id)
            .filter(
                AttendanceRecord.student_id == student_id,
                AttendanceSession.session_status == SessionStatus.CLOSED,
            )
        )
        if semester_id is not None:
            attendance_query = attendance_query.filter(ClassSection.semester_id == semester_id)
            total_query = total_query.filter(ClassSection.semester_id == semester_id)
        attended_count = attendance_query.filter(
            AttendanceRecord.attendance_status.in_([
                AttendanceStatus.PRESENT, AttendanceStatus.LATE
            ])
        ).scalar() or 0
        total_sessions = total_query.scalar() or 0

        rate = round((attended_count / total_sessions * 100.0), 1) if total_sessions > 0 else None

        # Chỉ các buổi đã đóng mới được tính là dữ liệu chuyên cần hoàn chỉnh.
        recent_query = (
            db.query(AttendanceRecord, AttendanceSession, ClassSection.section_code, Subject.subject_name)
            .join(AttendanceSession, AttendanceRecord.attendance_session_id == AttendanceSession.id)
            .join(ClassSection, AttendanceSession.class_section_id == ClassSection.id)
            .join(Subject, ClassSection.subject_id == Subject.id)
            .filter(
                AttendanceRecord.student_id == student_id,
                AttendanceSession.session_status == SessionStatus.CLOSED,
            )
        )
        if semester_id is not None:
            recent_query = recent_query.filter(ClassSection.semester_id == semester_id)
        recent_records = recent_query.order_by(AttendanceRecord.id.desc()).limit(10).all()
        history = []
        for rec, s, sec_code, sub_name in recent_records:
            history.append({
                "id": rec.id,
                "session_code": s.session_code,
                "section_code": sec_code,
                "subject_name": sub_name,
                "session_date": s.session_date.strftime("%d/%m/%Y"),
                "marked_at": rec.marked_at.strftime("%H:%M:%S") if rec.marked_at else None,
                "status": rec.attendance_status.value,
                "similarity_score": float(rec.similarity_score) if rec.similarity_score is not None else None
            })

        # Lịch học của sinh viên trong ngày hôm nay
        today = datetime.now(ZoneInfo("Asia/Ho_Chi_Minh")).date()
        today_weekday = today.isoweekday()
        today_query = (
            db.query(Schedule, ClassSection.section_code, Subject.subject_name, Classroom.room_code, Classroom.building_code)
            .join(ClassSection, Schedule.class_section_id == ClassSection.id)
            .join(Enrollment, ClassSection.id == Enrollment.class_section_id)
            .join(Subject, ClassSection.subject_id == Subject.id)
            .join(Classroom, Schedule.classroom_id == Classroom.id)
            .filter(
                Enrollment.student_id == student_id,
                Enrollment.enrollment_status == EnrollmentStatus.REGISTERED,
                Schedule.weekday == today_weekday,
                Schedule.schedule_status == ScheduleStatus.ACTIVE,
                Schedule.effective_from <= today,
                or_(Schedule.effective_until.is_(None), Schedule.effective_until >= today)
            )
        )
        if semester_id is not None:
            today_query = today_query.filter(ClassSection.semester_id == semester_id)
        today_schedules = today_query.order_by(Schedule.starts_at).all()
        today_classes_list = []
        for sch, sec_code, sub_name, room_code, bld_code in today_schedules:
            today_classes_list.append({
                "id": sch.id,
                "section_code": sec_code,
                "subject_name": sub_name,
                "room": f"{room_code} ({bld_code})",
                "starts_at": sch.starts_at.strftime("%H:%M"),
                "ends_at": sch.ends_at.strftime("%H:%M"),
            })

        face_profile = student.face_profile
        return {
            "student_id": student.id,
            "student_code": student.student_code,
            "student_name": student.user.full_name,
            "class_name": student.administrative_class.class_name,
            "has_face_profile": bool(
                face_profile
                and face_profile.profile_status == FaceProfileStatus.ACTIVE
            ),
            "face_profile_status": (
                face_profile.profile_status.value if face_profile else "NOT_REGISTERED"
            ),
            "enrolled_courses_count": enrolled_count,
            "semesters": semesters,
            "selected_semester_id": semester_id,
            "total_attended_sessions": attended_count,
            "attendance_rate": rate,
            "today_classes": today_classes_list,
            "recent_attendance_history": history
        }

dashboard_service = DashboardService()
