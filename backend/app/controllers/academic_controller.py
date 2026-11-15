from typing import Optional
from sqlalchemy.orm import Session
from backend.app.services.academic_service import academic_service
from backend.app.models.user import User
from backend.app.schemas.academic import (
    DepartmentCreate, DepartmentUpdate, AdministrativeClassCreate, AdministrativeClassUpdate,
    StudentCreate, LecturerCreate, LecturerUpdate, LecturerAccountStatusUpdate,
    StudentAdminUpdate, StudentAccountStatusUpdate, SubjectCreate, SubjectUpdate,
    SemesterCreate, SemesterUpdate, ClassroomCreate, ClassroomUpdate,
    ClassSectionCreate, ClassSectionUpdate, EnrollmentCreate, EnrollmentStatusUpdate,
    ScheduleCreate, ScheduleUpdate, ScheduleChangeLogCreate
)


class AcademicController:

    # 1. Departments
    @staticmethod
    def get_departments(db: Session):
        return academic_service.get_departments(db)

    @staticmethod
    def create_department(data: DepartmentCreate, db: Session):
        return academic_service.create_department(db, data)

    @staticmethod
    def update_department(department_id: int, data: DepartmentUpdate, db: Session):
        return academic_service.update_department(db, department_id, data)

    # 2. Administrative classes
    @staticmethod
    def get_admin_classes(department_id: Optional[int], db: Session):
        return academic_service.get_admin_classes(db, department_id)

    @staticmethod
    def create_admin_class(data: AdministrativeClassCreate, db: Session):
        return academic_service.create_admin_class(db, data)

    @staticmethod
    def update_admin_class(class_id: int, data: AdministrativeClassUpdate, db: Session):
        return academic_service.update_admin_class(db, class_id, data)

    # 3. Students
    @staticmethod
    def get_students(search: Optional[str], dept_id: Optional[int], current_user: Optional[User], db: Session):
        return academic_service.get_students(db, search, dept_id, current_user)

    @staticmethod
    def create_student(data: StudentCreate, db: Session):
        return academic_service.create_student(db, data)

    @staticmethod
    def update_student(student_id: int, data: StudentAdminUpdate, db: Session):
        return academic_service.update_student(db, student_id, data)

    @staticmethod
    def update_student_account_status(
        student_id: int,
        data: StudentAccountStatusUpdate,
        db: Session,
        actor_user_id: int | None = None,
    ):
        return academic_service.update_student_account_status(
            db, student_id, data, actor_user_id
        )

    # 4. Lecturers
    @staticmethod
    def get_lecturers(db: Session):
        return academic_service.get_lecturers(db)

    @staticmethod
    def create_lecturer(data: LecturerCreate, db: Session):
        return academic_service.create_lecturer(db, data)

    @staticmethod
    def update_lecturer(lecturer_id: int, data: LecturerUpdate, db: Session):
        return academic_service.update_lecturer(db, lecturer_id, data)

    @staticmethod
    def update_lecturer_account_status(lecturer_id: int, data: LecturerAccountStatusUpdate, db: Session):
        return academic_service.update_lecturer_account_status(db, lecturer_id, data)

    # 5. Subjects
    @staticmethod
    def get_subjects(db: Session, department_id: Optional[int] = None):
        return academic_service.get_subjects(db, department_id)

    @staticmethod
    def create_subject(data: SubjectCreate, db: Session):
        return academic_service.create_subject(db, data)

    @staticmethod
    def update_subject(subject_id: int, data: SubjectUpdate, db: Session):
        return academic_service.update_subject(db, subject_id, data)

    # 6. Semesters & Classrooms
    @staticmethod
    def get_semesters(db: Session):
        return academic_service.get_semesters(db)

    @staticmethod
    def create_semester(data: SemesterCreate, db: Session):
        return academic_service.create_semester(db, data)

    @staticmethod
    def update_semester(semester_id: int, data: SemesterUpdate, db: Session):
        return academic_service.update_semester(db, semester_id, data)

    @staticmethod
    def get_classrooms(db: Session):
        return academic_service.get_classrooms(db)

    @staticmethod
    def create_classroom(data: ClassroomCreate, db: Session):
        return academic_service.create_classroom(db, data)

    @staticmethod
    def update_classroom(classroom_id: int, data: ClassroomUpdate, db: Session):
        return academic_service.update_classroom(db, classroom_id, data)

    # 7. Class sections
    @staticmethod
    def get_class_sections(
        lecturer_id: Optional[int],
        semester_id: Optional[int],
        db: Session,
        department_id: Optional[int] = None,
    ):
        return academic_service.get_class_sections(db, lecturer_id, semester_id, department_id)

    @staticmethod
    def create_class_section(data: ClassSectionCreate, db: Session):
        return academic_service.create_class_section(db, data)

    @staticmethod
    def update_class_section(section_id: int, data: ClassSectionUpdate, db: Session):
        return academic_service.update_class_section(db, section_id, data)

    # 8. Enrollments
    @staticmethod
    def get_enrollments(
        class_section_id: Optional[int],
        student_id: Optional[int],
        db: Session,
        lecturer_id: Optional[int] = None,
    ):
        return academic_service.get_enrollments(db, class_section_id, student_id, lecturer_id)

    @staticmethod
    def enroll_student(current_user: User, data: EnrollmentCreate, db: Session):
        return academic_service.enroll_student(db, current_user, data)

    @staticmethod
    def update_enrollment_status(enrollment_id: int, data: EnrollmentStatusUpdate, db: Session):
        return academic_service.update_enrollment_status(db, enrollment_id, data)

    # 9. Schedules
    @staticmethod
    def get_schedules(
        lecturer_id: Optional[int],
        db: Session,
        department_id: Optional[int] = None,
        semester_id: Optional[int] = None,
        subject_id: Optional[int] = None,
    ):
        return academic_service.get_schedules(db, lecturer_id, department_id, semester_id, subject_id)

    @staticmethod
    def create_schedule(data: ScheduleCreate, db: Session):
        return academic_service.create_schedule(db, data)

    @staticmethod
    def update_schedule(schedule_id: int, data: ScheduleUpdate, current_user: User, db: Session):
        return academic_service.update_schedule(db, schedule_id, data, current_user)

    @staticmethod
    def log_schedule_change(current_user: User, data: ScheduleChangeLogCreate, db: Session):
        return academic_service.log_schedule_change(db, current_user, data)


academic_controller = AcademicController()
