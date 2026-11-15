from typing import Optional
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from backend.app.core.database import get_db
from backend.app.core.dependencies import get_current_user, require_roles
from backend.app.controllers.academic_controller import academic_controller
from backend.app.schemas.academic import (
    DepartmentCreate, DepartmentUpdate, AdministrativeClassCreate, AdministrativeClassUpdate,
    StudentCreate, LecturerCreate, LecturerUpdate, LecturerAccountStatusUpdate,
    StudentAdminUpdate, StudentAccountStatusUpdate, SubjectCreate, SubjectUpdate,
    SemesterCreate, SemesterUpdate, ClassroomCreate, ClassroomUpdate,
    ClassSectionCreate, ClassSectionUpdate, EnrollmentCreate, EnrollmentStatusUpdate,
    ScheduleCreate, ScheduleUpdate, ScheduleChangeLogCreate
)
from backend.app.models.user import User

router = APIRouter(prefix="", tags=["Quản lý Đào tạo"])


def _record_by_id(records, record_id: int):
    for record in records:
        candidate_id = record.get("id") if isinstance(record, dict) else getattr(record, "id", None)
        if candidate_id == record_id:
            return record
    raise HTTPException(status_code=404, detail="Không tìm thấy dữ liệu yêu cầu.")


# 1. Departments
@router.get("/departments", summary="Danh sách khoa", dependencies=[Depends(require_roles(["ADMIN"]))])
def list_departments(db: Session = Depends(get_db)):
    return academic_controller.get_departments(db)

@router.get("/departments/{department_id}", summary="Chi tiết khoa", dependencies=[Depends(require_roles(["ADMIN"]))])
def get_department(department_id: int, db: Session = Depends(get_db)):
    return _record_by_id(academic_controller.get_departments(db), department_id)

@router.post("/departments", summary="Thêm khoa mới", dependencies=[Depends(require_roles(["ADMIN"]))])
def create_department(data: DepartmentCreate, db: Session = Depends(get_db)):
    return academic_controller.create_department(data, db)

@router.patch("/departments/{department_id}", summary="Cập nhật thông tin khoa", dependencies=[Depends(require_roles(["ADMIN"]))])
def update_department(department_id: int, data: DepartmentUpdate, db: Session = Depends(get_db)):
    return academic_controller.update_department(department_id, data, db)

@router.delete("/departments/{department_id}", summary="Ngừng hoạt động khoa", dependencies=[Depends(require_roles(["ADMIN"]))])
def deactivate_department(department_id: int, db: Session = Depends(get_db)):
    return academic_controller.update_department(department_id, DepartmentUpdate(is_active=False), db)

# 2. Administrative Classes
@router.get("/administrative-classes", summary="Danh sách lớp hành chính", dependencies=[Depends(require_roles(["ADMIN"]))])
def list_admin_classes(department_id: Optional[int] = None, db: Session = Depends(get_db)):
    return academic_controller.get_admin_classes(department_id, db)

@router.get("/administrative-classes/{class_id}", summary="Chi tiết lớp hành chính", dependencies=[Depends(require_roles(["ADMIN"]))])
def get_admin_class(class_id: int, db: Session = Depends(get_db)):
    return _record_by_id(academic_controller.get_admin_classes(None, db), class_id)

@router.post("/administrative-classes", summary="Tạo lớp hành chính", dependencies=[Depends(require_roles(["ADMIN"]))])
def create_admin_class(data: AdministrativeClassCreate, db: Session = Depends(get_db)):
    return academic_controller.create_admin_class(data, db)

@router.patch("/administrative-classes/{class_id}", summary="Cập nhật lớp hành chính", dependencies=[Depends(require_roles(["ADMIN"]))])
def update_admin_class(class_id: int, data: AdministrativeClassUpdate, db: Session = Depends(get_db)):
    return academic_controller.update_admin_class(class_id, data, db)

@router.delete("/administrative-classes/{class_id}", summary="Ngừng hoạt động lớp hành chính", dependencies=[Depends(require_roles(["ADMIN"]))])
def deactivate_admin_class(class_id: int, db: Session = Depends(get_db)):
    return academic_controller.update_admin_class(class_id, AdministrativeClassUpdate(is_active=False), db)

# 3. Students
@router.get("/students", summary="Danh sách sinh viên", dependencies=[Depends(require_roles(["ADMIN", "LECTURER"]))])
def list_students(
    search: Optional[str] = None,
    dept_id: Optional[int] = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    return academic_controller.get_students(search, dept_id, current_user, db)

@router.get("/students/{student_id}", summary="Chi tiết sinh viên", dependencies=[Depends(require_roles(["ADMIN"]))])
def get_student(student_id: int, current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return _record_by_id(academic_controller.get_students(None, None, current_user, db), student_id)

@router.post("/students", summary="Thêm sinh viên mới", dependencies=[Depends(require_roles(["ADMIN"]))])
def create_student(data: StudentCreate, db: Session = Depends(get_db)):
    return academic_controller.create_student(data, db)

@router.patch("/students/{student_id}", summary="Cập nhật hồ sơ sinh viên", dependencies=[Depends(require_roles(["ADMIN"]))])
def update_student(student_id: int, data: StudentAdminUpdate, db: Session = Depends(get_db)):
    return academic_controller.update_student(student_id, data, db)

@router.patch("/students/{student_id}/account-status", summary="Khóa hoặc mở khóa tài khoản sinh viên", dependencies=[Depends(require_roles(["ADMIN"]))])
def update_student_account_status(
    student_id: int,
    data: StudentAccountStatusUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return academic_controller.update_student_account_status(
        student_id, data, db, current_user.user_id
    )

@router.delete("/students/{student_id}", summary="Vô hiệu hóa tài khoản sinh viên", dependencies=[Depends(require_roles(["ADMIN"]))])
def deactivate_student(
    student_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return academic_controller.update_student_account_status(
        student_id,
        StudentAccountStatusUpdate(account_status="DISABLED"),
        db,
        current_user.user_id,
    )

# 4. Lecturers
@router.get("/lecturers", summary="Danh sách giảng viên", dependencies=[Depends(require_roles(["ADMIN"]))])
def list_lecturers(db: Session = Depends(get_db)):
    return academic_controller.get_lecturers(db)

@router.get("/lecturers/{lecturer_id}", summary="Chi tiết giảng viên", dependencies=[Depends(require_roles(["ADMIN"]))])
def get_lecturer(lecturer_id: int, db: Session = Depends(get_db)):
    return _record_by_id(academic_controller.get_lecturers(db), lecturer_id)

@router.post("/lecturers", summary="Thêm giảng viên mới", dependencies=[Depends(require_roles(["ADMIN"]))])
def create_lecturer(data: LecturerCreate, db: Session = Depends(get_db)):
    return academic_controller.create_lecturer(data, db)

@router.patch("/lecturers/{lecturer_id}", summary="Cập nhật thông tin giảng viên", dependencies=[Depends(require_roles(["ADMIN"]))])
def update_lecturer(lecturer_id: int, data: LecturerUpdate, db: Session = Depends(get_db)):
    return academic_controller.update_lecturer(lecturer_id, data, db)

@router.patch("/lecturers/{lecturer_id}/account-status", summary="Khóa/Mở khóa tài khoản giảng viên", dependencies=[Depends(require_roles(["ADMIN"]))])
def update_lecturer_account_status(lecturer_id: int, data: LecturerAccountStatusUpdate, db: Session = Depends(get_db)):
    return academic_controller.update_lecturer_account_status(lecturer_id, data, db)

@router.delete("/lecturers/{lecturer_id}", summary="Vô hiệu hóa tài khoản giảng viên", dependencies=[Depends(require_roles(["ADMIN"]))])
def deactivate_lecturer(lecturer_id: int, db: Session = Depends(get_db)):
    return academic_controller.update_lecturer_account_status(
        lecturer_id, LecturerAccountStatusUpdate(account_status="DISABLED"), db
    )

# 5. Subjects
@router.get("/subjects", summary="Danh sách môn học", dependencies=[Depends(require_roles(["ADMIN"]))])
def list_subjects(department_id: Optional[int] = None, db: Session = Depends(get_db)):
    return academic_controller.get_subjects(db, department_id)

@router.get("/subjects/{subject_id}", summary="Chi tiết môn học", dependencies=[Depends(require_roles(["ADMIN"]))])
def get_subject(subject_id: int, db: Session = Depends(get_db)):
    return _record_by_id(academic_controller.get_subjects(db), subject_id)

@router.post("/subjects", summary="Thêm môn học mới", dependencies=[Depends(require_roles(["ADMIN"]))])
def create_subject(data: SubjectCreate, db: Session = Depends(get_db)):
    return academic_controller.create_subject(data, db)

@router.patch("/subjects/{subject_id}", summary="Cập nhật môn học", dependencies=[Depends(require_roles(["ADMIN"]))])
def update_subject(subject_id: int, data: SubjectUpdate, db: Session = Depends(get_db)):
    return academic_controller.update_subject(subject_id, data, db)

@router.delete("/subjects/{subject_id}", summary="Ngừng sử dụng môn học", dependencies=[Depends(require_roles(["ADMIN"]))])
def deactivate_subject(subject_id: int, db: Session = Depends(get_db)):
    return academic_controller.update_subject(subject_id, SubjectUpdate(is_active=False), db)

# 6. Semesters & Classrooms
@router.get("/semesters", summary="Danh sách học kỳ", dependencies=[Depends(require_roles(["ADMIN"]))])
def list_semesters(db: Session = Depends(get_db)):
    return academic_controller.get_semesters(db)

@router.get("/semesters/{semester_id}", summary="Chi tiết học kỳ", dependencies=[Depends(require_roles(["ADMIN"]))])
def get_semester(semester_id: int, db: Session = Depends(get_db)):
    return _record_by_id(academic_controller.get_semesters(db), semester_id)

@router.post("/semesters", summary="Tạo học kỳ mới", dependencies=[Depends(require_roles(["ADMIN"]))])
def create_semester(data: SemesterCreate, db: Session = Depends(get_db)):
    return academic_controller.create_semester(data, db)

@router.patch("/semesters/{semester_id}", summary="Cập nhật học kỳ", dependencies=[Depends(require_roles(["ADMIN"]))])
def update_semester(semester_id: int, data: SemesterUpdate, db: Session = Depends(get_db)):
    return academic_controller.update_semester(semester_id, data, db)

@router.delete("/semesters/{semester_id}", summary="Hủy học kỳ", dependencies=[Depends(require_roles(["ADMIN"]))])
def cancel_semester(semester_id: int, db: Session = Depends(get_db)):
    return academic_controller.update_semester(
        semester_id, SemesterUpdate(semester_status="CANCELLED"), db
    )

@router.get("/classrooms", summary="Danh sách phòng học", dependencies=[Depends(require_roles(["ADMIN"]))])
def list_classrooms(db: Session = Depends(get_db)):
    return academic_controller.get_classrooms(db)

@router.get("/classrooms/{classroom_id}", summary="Chi tiết phòng học", dependencies=[Depends(require_roles(["ADMIN"]))])
def get_classroom(classroom_id: int, db: Session = Depends(get_db)):
    return _record_by_id(academic_controller.get_classrooms(db), classroom_id)

@router.post("/classrooms", summary="Thêm phòng học mới", dependencies=[Depends(require_roles(["ADMIN"]))])
def create_classroom(data: ClassroomCreate, db: Session = Depends(get_db)):
    return academic_controller.create_classroom(data, db)

@router.patch("/classrooms/{classroom_id}", summary="Cập nhật thông tin phòng học", dependencies=[Depends(require_roles(["ADMIN"]))])
def update_classroom(classroom_id: int, data: ClassroomUpdate, db: Session = Depends(get_db)):
    return academic_controller.update_classroom(classroom_id, data, db)

@router.delete("/classrooms/{classroom_id}", summary="Ngừng sử dụng phòng học", dependencies=[Depends(require_roles(["ADMIN"]))])
def deactivate_classroom(classroom_id: int, db: Session = Depends(get_db)):
    return academic_controller.update_classroom(classroom_id, ClassroomUpdate(is_active=False), db)

# 7. Class Sections
@router.get("/class-sections", summary="Danh sách lớp học phần", dependencies=[Depends(require_roles(["ADMIN", "LECTURER"]))])
def list_class_sections(
    lecturer_id: Optional[int] = None,
    semester_id: Optional[int] = None,
    department_id: Optional[int] = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    roles = {ur.role.role_name for ur in current_user.user_roles if ur.role}
    if "ADMIN" not in roles:
        if not current_user.lecturer:
            from fastapi import HTTPException
            raise HTTPException(status_code=403, detail="Không tìm thấy hồ sơ giảng viên.")
        lecturer_id = current_user.lecturer.id
    return academic_controller.get_class_sections(lecturer_id, semester_id, db, department_id)

@router.get("/class-sections/{section_id}", summary="Chi tiết lớp học phần", dependencies=[Depends(require_roles(["ADMIN", "LECTURER"]))])
def get_class_section(
    section_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    roles = {ur.role.role_name for ur in current_user.user_roles if ur.role}
    lecturer_id = None if "ADMIN" in roles else (current_user.lecturer.id if current_user.lecturer else -1)
    return _record_by_id(academic_controller.get_class_sections(lecturer_id, None, db), section_id)

@router.post("/class-sections", summary="Tạo lớp học phần mới", dependencies=[Depends(require_roles(["ADMIN"]))])
def create_class_section(data: ClassSectionCreate, db: Session = Depends(get_db)):
    return academic_controller.create_class_section(data, db)

@router.patch("/class-sections/{section_id}", summary="Cập nhật lớp học phần", dependencies=[Depends(require_roles(["ADMIN"]))])
def update_class_section(section_id: int, data: ClassSectionUpdate, db: Session = Depends(get_db)):
    return academic_controller.update_class_section(section_id, data, db)

@router.delete("/class-sections/{section_id}", summary="Hủy lớp học phần", dependencies=[Depends(require_roles(["ADMIN"]))])
def cancel_class_section(section_id: int, db: Session = Depends(get_db)):
    return academic_controller.update_class_section(
        section_id, ClassSectionUpdate(section_status="CANCELLED"), db
    )

# 8. Enrollments
@router.get("/enrollments", summary="Danh sách đăng ký học phần", dependencies=[Depends(require_roles(["ADMIN", "LECTURER"]))])
def list_enrollments(
    class_section_id: Optional[int] = None,
    student_id: Optional[int] = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    roles = {ur.role.role_name for ur in current_user.user_roles if ur.role}
    lecturer_id = None
    if "ADMIN" not in roles:
        if not current_user.lecturer:
            raise HTTPException(status_code=403, detail="Không tìm thấy hồ sơ giảng viên.")
        lecturer_id = current_user.lecturer.id
    return academic_controller.get_enrollments(class_section_id, student_id, db, lecturer_id)

@router.get("/enrollments/{enrollment_id}", summary="Chi tiết đăng ký học phần", dependencies=[Depends(require_roles(["ADMIN", "LECTURER"]))])
def get_enrollment(
    enrollment_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    roles = {ur.role.role_name for ur in current_user.user_roles if ur.role}
    lecturer_id = None
    if "ADMIN" not in roles:
        if not current_user.lecturer:
            raise HTTPException(status_code=403, detail="Không tìm thấy hồ sơ giảng viên.")
        lecturer_id = current_user.lecturer.id
    return _record_by_id(academic_controller.get_enrollments(None, None, db, lecturer_id), enrollment_id)

@router.post("/enrollments", summary="Đăng ký học phần", dependencies=[Depends(require_roles(["ADMIN", "STUDENT"]))])
def enroll_student(
    data: EnrollmentCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    return academic_controller.enroll_student(current_user, data, db)

@router.patch("/enrollments/{enrollment_id}/status", summary="Cập nhật trạng thái đăng ký học phần", dependencies=[Depends(require_roles(["ADMIN"]))])
def update_enrollment_status(enrollment_id: int, data: EnrollmentStatusUpdate, db: Session = Depends(get_db)):
    return academic_controller.update_enrollment_status(enrollment_id, data, db)

@router.delete("/enrollments/{enrollment_id}", summary="Rút sinh viên khỏi lớp học phần", dependencies=[Depends(require_roles(["ADMIN"]))])
def withdraw_enrollment(enrollment_id: int, db: Session = Depends(get_db)):
    return academic_controller.update_enrollment_status(
        enrollment_id, EnrollmentStatusUpdate(enrollment_status="WITHDRAWN"), db
    )

# 9. Schedules
@router.post("/schedules", summary="Xếp lịch học phần", dependencies=[Depends(require_roles(["ADMIN"]))])
def create_schedule(data: ScheduleCreate, db: Session = Depends(get_db)):
    return academic_controller.create_schedule(data, db)

@router.get("/schedules/{schedule_id}", summary="Chi tiết lịch học", dependencies=[Depends(require_roles(["ADMIN", "LECTURER"]))])
def get_schedule(
    schedule_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    roles = {ur.role.role_name for ur in current_user.user_roles if ur.role}
    lecturer_id = None
    if "ADMIN" not in roles:
        if not current_user.lecturer:
            raise HTTPException(status_code=403, detail="Không tìm thấy hồ sơ giảng viên.")
        lecturer_id = current_user.lecturer.id
    return _record_by_id(academic_controller.get_schedules(lecturer_id, db), schedule_id)

@router.get("/schedules", summary="Danh sách lịch học", dependencies=[Depends(require_roles(["ADMIN", "LECTURER"]))])
def list_schedules(
    department_id: Optional[int] = None,
    semester_id: Optional[int] = None,
    subject_id: Optional[int] = None,
    lecturer_id: Optional[int] = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    roles = {ur.role.role_name for ur in current_user.user_roles if ur.role}
    if "ADMIN" not in roles:
        if not current_user.lecturer:
            from fastapi import HTTPException
            raise HTTPException(status_code=403, detail="Không tìm thấy hồ sơ giảng viên.")
        lecturer_id = current_user.lecturer.id
    return academic_controller.get_schedules(lecturer_id, db, department_id, semester_id, subject_id)

@router.patch("/schedules/{schedule_id}", summary="Cập nhật lịch học", dependencies=[Depends(require_roles(["ADMIN", "LECTURER"]))])
def update_schedule(
    schedule_id: int,
    data: ScheduleUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    return academic_controller.update_schedule(schedule_id, data, current_user, db)

@router.delete("/schedules/{schedule_id}", summary="Ngừng lịch học", dependencies=[Depends(require_roles(["ADMIN"]))])
def cancel_schedule(schedule_id: int, current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return academic_controller.update_schedule(
        schedule_id,
        ScheduleUpdate(schedule_status="CANCELLED", change_reason="Ngừng lịch theo yêu cầu quản trị viên"),
        current_user,
        db,
    )

@router.post("/schedule-change-logs", summary="Ghi nhật ký thay đổi lịch học", dependencies=[Depends(require_roles(["ADMIN", "LECTURER"]))])
def log_schedule_change(
    data: ScheduleChangeLogCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    return academic_controller.log_schedule_change(current_user, data, db)
