from datetime import date, time
from typing import Any, Literal

from pydantic import BaseModel, Field


class DepartmentCreate(BaseModel):
    department_code: str = Field(..., max_length=32)
    department_name: str = Field(..., max_length=160)
    description: str | None = Field(None, max_length=500)
    is_active: bool = True


class AdministrativeClassCreate(BaseModel):
    class_code: str = Field(..., max_length=32)
    class_name: str = Field(..., max_length=120)
    department_id: int
    admission_year: int | None = Field(None, ge=1901, le=2155)
    is_active: bool = True


class DepartmentUpdate(BaseModel):
    department_name: str | None = Field(None, max_length=160)
    description: str | None = Field(None, max_length=500)
    is_active: bool | None = None


class AdministrativeClassUpdate(BaseModel):
    class_name: str | None = Field(None, max_length=120)
    admission_year: int | None = Field(None, ge=1901, le=2155)
    is_active: bool | None = None


class StudentCreate(BaseModel):
    student_code: str = Field(..., max_length=32)
    administrative_class_id: int
    full_name: str
    email: str
    phone: str | None = Field(None, max_length=32)
    password: str = Field(..., min_length=6)
    date_of_birth: date | None = None


class StudentAdminUpdate(BaseModel):
    full_name: str | None = None
    phone: str | None = Field(None, max_length=32)
    administrative_class_id: int | None = None


class StudentAccountStatusUpdate(BaseModel):
    account_status: Literal["ACTIVE", "PENDING", "DISABLED", "LOCKED"]


class LecturerCreate(BaseModel):
    lecturer_code: str = Field(..., max_length=32)
    department_id: int
    status: Literal["ACTIVE", "INACTIVE"] = "ACTIVE"
    full_name: str
    email: str
    phone: str | None = Field(None, max_length=32)
    password: str = Field(..., min_length=6)


class LecturerUpdate(BaseModel):
    full_name: str | None = None
    phone: str | None = Field(None, max_length=32)
    department_id: int | None = None
    status: Literal["ACTIVE", "INACTIVE"] | None = None


class LecturerAccountStatusUpdate(BaseModel):
    account_status: Literal["ACTIVE", "DISABLED", "LOCKED"]


class SubjectCreate(BaseModel):
    subject_code: str = Field(..., max_length=32)
    subject_name: str = Field(..., max_length=180)
    credits: int = Field(..., ge=1, le=255)
    description: str | None = Field(None, max_length=1000)
    is_active: bool = True
    department_ids: list[int] | None = None


class SubjectUpdate(BaseModel):
    subject_name: str | None = Field(None, max_length=180)
    credits: int | None = Field(None, ge=1, le=255)
    description: str | None = Field(None, max_length=1000)
    is_active: bool | None = None
    department_ids: list[int] | None = None


class SemesterCreate(BaseModel):
    semester_code: str = Field(..., max_length=32)
    semester_name: str = Field(..., max_length=100)
    start_date: date
    end_date: date
    semester_status: Literal["PLANNED", "ACTIVE", "COMPLETED", "CANCELLED"] = "PLANNED"


class SemesterUpdate(BaseModel):
    semester_name: str | None = Field(None, max_length=100)
    start_date: date | None = None
    end_date: date | None = None
    semester_status: Literal["PLANNED", "ACTIVE", "COMPLETED", "CANCELLED"] | None = None


class ClassroomCreate(BaseModel):
    campus_code: str = Field(..., max_length=32)
    building_code: str = Field(..., max_length=32)
    room_code: str = Field(..., max_length=32)
    capacity: int = Field(..., ge=1, le=65535)
    is_active: bool = True


class ClassroomUpdate(BaseModel):
    capacity: int | None = Field(None, ge=1, le=65535)
    is_active: bool | None = None


class ClassSectionCreate(BaseModel):
    section_code: str = Field(..., max_length=32)
    subject_id: int
    semester_id: int
    lecturer_id: int
    capacity: int | None = Field(None, ge=1, le=65535)
    section_status: Literal["PLANNED", "OPEN", "IN_PROGRESS", "COMPLETED", "CANCELLED"] = "PLANNED"


class ClassSectionUpdate(BaseModel):
    capacity: int | None = Field(None, ge=1, le=65535)
    section_status: Literal["PLANNED", "OPEN", "IN_PROGRESS", "COMPLETED", "CANCELLED"] | None = None
    lecturer_id: int | None = None
    subject_id: int | None = None


class EnrollmentCreate(BaseModel):
    student_id: int
    class_section_id: int


class EnrollmentStatusUpdate(BaseModel):
    enrollment_status: Literal["REGISTERED", "WITHDRAWN", "COMPLETED"]


class ScheduleCreate(BaseModel):
    class_section_id: int
    classroom_id: int
    weekday: int = Field(..., ge=1, le=7, description="ISO weekday: Monday=1 through Sunday=7")
    starts_at: time
    ends_at: time
    effective_from: date
    effective_until: date | None = None


class ScheduleUpdate(BaseModel):
    classroom_id: int | None = None
    weekday: int | None = Field(None, ge=1, le=7)
    starts_at: time | None = None
    ends_at: time | None = None
    effective_from: date | None = None
    effective_until: date | None = None
    schedule_status: Literal["ACTIVE", "SUSPENDED", "CANCELLED"] | None = None
    change_reason: str | None = Field(None, max_length=500)


class ScheduleChangeLogCreate(BaseModel):
    schedule_id: int
    new_classroom_id: int | None = None
    new_starts_at: time | None = None
    new_ends_at: time | None = None
    reason: str = Field(..., min_length=1, max_length=500)


class ScheduleChangeLogResponse(BaseModel):
    id: int
    schedule_id: int
    changed_by: int
    changed_by_name: str | None = None
    change_reason: str
    before_data: dict[str, Any]
    after_data: dict[str, Any]
    changed_at: date
