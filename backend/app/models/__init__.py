from backend.app.core.database import Base

# Import all 21 original models + email_otp
from backend.app.models.role import Role
from backend.app.models.user import User, AccountStatus
from backend.app.models.user_role import UserRole
from backend.app.models.user_session import UserSession
from backend.app.models.department import Department
from backend.app.models.administrative_class import AdministrativeClass
from backend.app.models.student import Student, StudentStatus, AcademicStatus
from backend.app.models.lecturer import Lecturer, LecturerStatus
from backend.app.models.subject import Subject
from backend.app.models.semester import Semester, SemesterStatus
from backend.app.models.classroom import Classroom
from backend.app.models.class_section import ClassSection, SectionStatus
from backend.app.models.enrollment import Enrollment, EnrollmentStatus
from backend.app.models.schedule import Schedule, ScheduleStatus
from backend.app.models.schedule_change_log import ScheduleChangeLog, ScheduleChangeType
from backend.app.models.face_profile import FaceProfile, FaceProfileStatus
from backend.app.models.attendance_session import AttendanceSession, SessionStatus
from backend.app.models.attendance_record import AttendanceRecord, AttendanceStatus, RecognitionStatus, AttendanceSource
from backend.app.models.attendance_round_record import AttendanceRoundRecord, AttendanceRoundType
from backend.app.models.recognition_attempt import RecognitionAttempt, RecognitionOutcome
from backend.app.models.attendance_adjustment import AttendanceAdjustment
from backend.app.models.attendance_review_request import (
    AttendanceReviewRequest,
    AttendanceReviewStatus,
)
from backend.app.models.audit_log import AuditLog
from backend.app.models.email_otp import EmailOTP, OTPPurpose
from backend.app.models.face_challenge import FaceChallenge
from backend.app.models.department_subject import department_subjects

__all__ = [
    "Base",
    "department_subjects",
    "Role",
    "User",
    "AccountStatus",
    "UserRole",
    "UserSession",
    "Department",
    "AdministrativeClass",
    "Student",
    "StudentStatus",
    "AcademicStatus",
    "Lecturer",
    "LecturerStatus",
    "Subject",
    "Semester",
    "Classroom",
    "ClassSection",
    "SectionStatus",
    "Enrollment",
    "EnrollmentStatus",
    "Schedule",
    "ScheduleStatus",
    "SemesterStatus",
    "ScheduleChangeLog",
    "ScheduleChangeType",
    "FaceProfile",
    "FaceProfileStatus",
    "AttendanceSession",
    "SessionStatus",
    "AttendanceRecord",
    "AttendanceStatus",
    "RecognitionStatus",
    "AttendanceSource",
    "AttendanceRoundRecord",
    "AttendanceRoundType",
    "RecognitionAttempt",
    "RecognitionOutcome",
    "AttendanceAdjustment",
    "AttendanceReviewRequest",
    "AttendanceReviewStatus",
    "AuditLog",
    "EmailOTP",
    "OTPPurpose",
    "FaceChallenge",
]
