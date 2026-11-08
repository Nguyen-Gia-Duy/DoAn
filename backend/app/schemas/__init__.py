from backend.app.schemas.auth import (
    LoginRequest, TokenResponse, RegisterStudentRequest, VerifyOTPRequest,
    ResendOTPRequest, ForgotPasswordRequest, ResetPasswordRequest, ChangePasswordRequest, UserProfileResponse
)
from backend.app.schemas.academic import (
    DepartmentCreate, DepartmentUpdate, AdministrativeClassCreate, AdministrativeClassUpdate,
    StudentCreate, LecturerCreate, LecturerUpdate, LecturerAccountStatusUpdate,
    StudentAdminUpdate, StudentAccountStatusUpdate, SubjectCreate, SubjectUpdate, SemesterCreate, SemesterUpdate,
    ClassroomCreate, ClassroomUpdate, ClassSectionCreate, ClassSectionUpdate, EnrollmentCreate, EnrollmentStatusUpdate,
    ScheduleCreate, ScheduleUpdate, ScheduleChangeLogCreate
)
from backend.app.schemas.attendance import (
    FaceRegisterRequest, VerifyPoseRequest, AttendanceSessionCreate,
    FaceCheckInRequest, AttendanceAdjustmentCreate
)
from backend.app.schemas.dashboard import (
    AdminDashboardStats, LecturerDashboardStats, StudentDashboardStats
)

__all__ = [
    "LoginRequest", "TokenResponse", "RegisterStudentRequest", "VerifyOTPRequest",
    "ResendOTPRequest", "ForgotPasswordRequest", "ResetPasswordRequest", "ChangePasswordRequest", "UserProfileResponse",
    "DepartmentCreate", "DepartmentUpdate", "AdministrativeClassCreate", "AdministrativeClassUpdate",
    "StudentCreate", "LecturerCreate", "LecturerUpdate", "LecturerAccountStatusUpdate",
    "StudentAdminUpdate", "StudentAccountStatusUpdate", "SubjectCreate", "SubjectUpdate",
    "SemesterCreate", "SemesterUpdate", "ClassroomCreate", "ClassroomUpdate",
    "ClassSectionCreate", "ClassSectionUpdate", "EnrollmentCreate", "EnrollmentStatusUpdate",
    "ScheduleCreate", "ScheduleUpdate", "ScheduleChangeLogCreate",
    "FaceRegisterRequest", "VerifyPoseRequest",
    "AttendanceSessionCreate", "FaceCheckInRequest", "AttendanceAdjustmentCreate",
    "AdminDashboardStats", "LecturerDashboardStats", "StudentDashboardStats"
]
