import json
from backend.app.models.audit_log import AuditLog
from datetime import datetime, date, time
from typing import List, Dict, Any, Optional
from sqlalchemy.orm import Session
from sqlalchemy import or_, func
from fastapi import HTTPException, status
from backend.app.models.department import Department
from backend.app.models.administrative_class import AdministrativeClass
from backend.app.models.student import Student, AcademicStatus
from backend.app.models.lecturer import Lecturer, LecturerStatus
from backend.app.models.subject import Subject
from backend.app.models.semester import Semester, SemesterStatus
from backend.app.models.classroom import Classroom
from backend.app.models.class_section import ClassSection, SectionStatus
from backend.app.models.enrollment import Enrollment, EnrollmentStatus
from backend.app.models.schedule import Schedule, ScheduleStatus
from backend.app.models.schedule_change_log import ScheduleChangeLog, ScheduleChangeType
from backend.app.models.user import User, AccountStatus
from backend.app.models.email_otp import EmailOTP, OTPPurpose
from backend.app.models.role import Role
from backend.app.models.user_role import UserRole
from backend.app.core.security import get_password_hash
from backend.app.schemas.academic import (
    DepartmentCreate, DepartmentUpdate, AdministrativeClassCreate, AdministrativeClassUpdate,
    StudentCreate, LecturerCreate, LecturerUpdate, LecturerAccountStatusUpdate,
    StudentAdminUpdate, StudentAccountStatusUpdate, SubjectCreate, SubjectUpdate,
    SemesterCreate, SemesterUpdate, ClassroomCreate, ClassroomUpdate,
    ClassSectionCreate, ClassSectionUpdate, EnrollmentCreate, EnrollmentStatusUpdate,
    ScheduleCreate, ScheduleUpdate, ScheduleChangeLogCreate
)
from backend.app.schemas.auth import RegisterStudentRequest
from backend.app.services.auth_service import AuthService


def check_last_admin_protection(db: Session, target_user: User) -> None:
    """Ngăn chặn việc khóa, vô hiệu hóa hoặc xóa quyền của Quản trị viên (ADMIN) duy nhất."""
    is_admin = any(
        (ur.role.role_name == "ADMIN" if ur.role else False)
        for ur in target_user.user_roles
    )
    if is_admin:
        admin_role = db.query(Role).filter(Role.role_name == "ADMIN").first()
        if admin_role:
            other_active_admin_count = (
                db.query(func.count(User.user_id))
                .join(UserRole, User.user_id == UserRole.user_id)
                .filter(
                    UserRole.role_id == admin_role.id,
                    User.account_status == AccountStatus.ACTIVE,
                    User.user_id != target_user.user_id
                )
                .scalar() or 0
            )
            if other_active_admin_count == 0:
                raise HTTPException(
                    status_code=400,
                    detail="Không thể khóa hoặc thay đổi trạng thái của Quản trị viên (ADMIN) duy nhất đang hoạt động."
                )


class AcademicService:
    @staticmethod
    def _section_capacity_limit(db: Session, section: ClassSection) -> int | None:
        limits = [section.max_capacity] if section.max_capacity is not None else []
        room_capacities = (
            db.query(Classroom.capacity)
            .join(Schedule, Schedule.classroom_id == Classroom.id)
            .filter(
                Schedule.class_section_id == section.id,
                Schedule.schedule_status == ScheduleStatus.ACTIVE,
            )
            .all()
        )
        limits.extend(capacity for (capacity,) in room_capacities)
        return min(limits) if limits else None

    # 1. Departments
    @staticmethod
    def get_departments(db: Session) -> List[Department]:
        return db.query(Department).all()

    @staticmethod
    def create_department(db: Session, data: DepartmentCreate) -> Department:
        department_code = data.department_code.strip()
        existing = db.query(Department).filter(Department.department_code == department_code).first()
        if existing:
            raise HTTPException(status_code=400, detail=f"Mã khoa '{department_code}' đã tồn tại.")
        values = data.model_dump()
        values["department_code"] = department_code
        values["department_name"] = data.department_name.strip()
        dept = Department(**values)
        db.add(dept)
        db.commit()
        db.refresh(dept)
        return dept

    @staticmethod
    def update_department(db: Session, department_id: int, data: DepartmentUpdate) -> Department:
        dept = db.query(Department).filter(Department.id == department_id).first()
        if not dept:
            raise HTTPException(status_code=404, detail="Khoa không tồn tại.")
        updates = data.model_dump(exclude_unset=True)
        for key, value in updates.items():
            setattr(dept, key, value)
        db.commit()
        db.refresh(dept)
        return dept

    # 2. Administrative Classes
    @staticmethod
    def get_admin_classes(db: Session, department_id: Optional[int] = None) -> List[Dict[str, Any]]:
        query = db.query(AdministrativeClass, Department.department_name).join(
            Department, AdministrativeClass.department_id == Department.id
        )
        if department_id:
            query = query.filter(AdministrativeClass.department_id == department_id)
        results = []
        for ac, dept_name in query.all():
            results.append({
                "id": ac.id,
                "class_code": ac.class_code,
                "class_name": ac.class_name,
                "department_id": ac.department_id,
                "department_name": dept_name,
                "admission_year": ac.admission_year,
                "is_active": ac.is_active,
            })
        return results

    @staticmethod
    def create_admin_class(db: Session, data: AdministrativeClassCreate) -> AdministrativeClass:
        department = db.query(Department).filter(Department.id == data.department_id).first()
        if not department:
            raise HTTPException(status_code=404, detail="Khoa không tồn tại.")
        if not department.is_active:
            raise HTTPException(status_code=400, detail="Không thể tạo lớp hành chính thuộc khoa đã ngừng hoạt động.")
        class_code = data.class_code.strip()
        existing = db.query(AdministrativeClass).filter(
            AdministrativeClass.department_id == data.department_id,
            AdministrativeClass.class_code == class_code,
        ).first()
        if existing:
            raise HTTPException(status_code=400, detail=f"Mã lớp hành chính '{class_code}' đã tồn tại.")
        values = data.model_dump()
        values["class_code"] = class_code
        values["class_name"] = data.class_name.strip()
        ac = AdministrativeClass(**values)
        db.add(ac)
        db.commit()
        db.refresh(ac)
        return ac

    @staticmethod
    def update_admin_class(db: Session, class_id: int, data: AdministrativeClassUpdate) -> Dict[str, Any]:
        ac = db.query(AdministrativeClass).filter(AdministrativeClass.id == class_id).first()
        if not ac:
            raise HTTPException(status_code=404, detail="Lớp hành chính không tồn tại.")
        updates = data.model_dump(exclude_unset=True)
        for key, value in updates.items():
            setattr(ac, key, value)
        db.commit()
        db.refresh(ac)
        return {
            "id": ac.id,
            "class_code": ac.class_code,
            "class_name": ac.class_name,
            "department_id": ac.department_id,
            "admission_year": ac.admission_year,
            "is_active": ac.is_active,
        }

    # 3. Students
    @staticmethod
    def get_students(
        db: Session,
        search: Optional[str] = None,
        dept_id: Optional[int] = None,
        current_user: Optional[User] = None
    ) -> List[Dict[str, Any]]:
        query = (
            db.query(Student, User, AdministrativeClass.class_code, Department.department_name,
                     AdministrativeClass.department_id)
            .join(User, Student.user_id == User.id)
            .join(AdministrativeClass, Student.administrative_class_id == AdministrativeClass.id)
            .join(Department, AdministrativeClass.department_id == Department.id)
        )

        # Scoping: Nếu là giảng viên (không phải ADMIN), chỉ xem sinh viên các lớp học phần mình phụ trách
        if current_user:
            roles = {ur.role.role_name for ur in current_user.user_roles if ur.role}
            if "ADMIN" not in roles:
                if not current_user.lecturer:
                    return []
                lecturer_sections = db.query(ClassSection.id).filter(
                    ClassSection.lecturer_id == current_user.lecturer.id
                ).all()
                sec_ids = [s.id for s in lecturer_sections]
                if not sec_ids:
                    return []
                enrolled_students = db.query(Enrollment.student_id).filter(
                    Enrollment.class_section_id.in_(sec_ids),
                    Enrollment.enrollment_status == EnrollmentStatus.REGISTERED
                ).all()
                student_ids = [e.student_id for e in enrolled_students]
                if not student_ids:
                    return []
                query = query.filter(Student.id.in_(student_ids))

        if dept_id:
            query = query.filter(AdministrativeClass.department_id == dept_id)
        if search:
            s = f"%{search}%"
            query = query.filter(
                or_(
                    Student.student_code.ilike(s),
                    User.full_name.ilike(s),
                    User.email.ilike(s)
                )
            )
        
        results = []
        for st, u, c_code, d_name, department_id in query.all():
            has_face = bool(st.face_profile and st.face_profile.profile_status.value == "ACTIVE")
            results.append({
                "id": st.id,
                "user_id": st.user_id,
                "student_code": st.student_code,
                "full_name": u.full_name,
                "email": u.email,
                "phone": u.phone,
                "administrative_class_id": st.administrative_class_id,
                "class_code": c_code,
                "department_id": department_id,
                "department_name": d_name,
                "date_of_birth": st.date_of_birth,
                "student_status": st.student_status.value,
                "account_status": u.account_status.value,
                "has_face_profile": has_face,
                "created_at": st.created_at
            })
        return results

    @staticmethod
    def create_student(db: Session, data: StudentCreate) -> Dict[str, Any]:
        admin_class = db.query(AdministrativeClass).filter(
            AdministrativeClass.id == data.administrative_class_id
        ).first()
        if not admin_class:
            raise HTTPException(status_code=404, detail="Lớp hành chính không tồn tại.")
        if not admin_class.is_active:
            raise HTTPException(status_code=400, detail="Không thể tạo sinh viên thuộc lớp hành chính đã ngừng hoạt động.")
        request = RegisterStudentRequest(
            student_code=data.student_code,
            full_name=data.full_name,
            email=data.email,
            password=data.password,
            phone=data.phone,
            administrative_class_id=data.administrative_class_id,
            department_id=admin_class.department_id,
            date_of_birth=data.date_of_birth,
        )
        return AuthService.register_student(db, request)

    @staticmethod
    def update_student(db: Session, student_id: int, data: StudentAdminUpdate) -> Dict[str, Any]:
        student = db.query(Student).filter(Student.id == student_id).first()
        if not student:
            raise HTTPException(status_code=404, detail="Sinh viên không tồn tại.")
        user = db.query(User).filter(User.user_id == student.user_id).first()
        updates = data.model_dump(exclude_unset=True)
        if "full_name" in updates:
            full_name = (updates["full_name"] or "").strip()
            if not full_name:
                raise HTTPException(status_code=400, detail="Họ tên không được để trống.")
            user.display_name = full_name
        if "phone" in updates:
            user.phone_number = updates["phone"]

        class_id = updates.get("administrative_class_id", student.administrative_class_id)
        admin_class = db.query(AdministrativeClass).filter(AdministrativeClass.id == class_id).first()
        if not admin_class:
            raise HTTPException(status_code=404, detail="Lớp hành chính không tồn tại.")
        if not admin_class.is_active:
            raise HTTPException(status_code=400, detail="Không thể chuyển sinh viên vào lớp hành chính đã ngừng hoạt động.")
        student.administrative_class_id = class_id
        db.commit()
        return {"id": student.id, "full_name": user.full_name, "account_status": user.account_status.value}

    @staticmethod
    def update_student_account_status(
        db: Session,
        student_id: int,
        data: StudentAccountStatusUpdate,
        actor_user_id: int | None = None,
    ) -> Dict[str, Any]:
        student = db.query(Student).filter(Student.id == student_id).first()
        if not student:
            raise HTTPException(status_code=404, detail="Sinh viên không tồn tại.")
        user = db.query(User).filter(User.user_id == student.user_id).first()
        requested_status = AccountStatus(data.account_status)
        if user.account_status == requested_status:
            return {"id": student.id, "account_status": user.account_status.value}

        registration_otp = db.query(EmailOTP).filter(
            EmailOTP.user_id == user.user_id,
            EmailOTP.purpose == OTPPurpose.REGISTRATION,
        )
        has_registration_otp = registration_otp.first() is not None
        registration_verified = registration_otp.filter(
            EmailOTP.consumed_at.isnot(None)
        ).first() is not None

        if requested_status == AccountStatus.ACTIVE:
            if user.account_status == AccountStatus.PENDING:
                raise HTTPException(
                    status_code=400,
                    detail="Tài khoản chờ xác minh chỉ được kích hoạt bằng OTP.",
                )
            if has_registration_otp and not registration_verified:
                raise HTTPException(
                    status_code=400,
                    detail=(
                        "Tài khoản chưa xác minh OTP. Đưa trạng thái về PENDING, "
                        "gửi lại OTP và hoàn tất xác minh trước khi kích hoạt."
                    ),
                )
        elif requested_status == AccountStatus.PENDING:
            if user.account_status not in (AccountStatus.DISABLED, AccountStatus.LOCKED):
                raise HTTPException(
                    status_code=400,
                    detail="Chỉ có thể mở lại quy trình OTP cho tài khoản đã bị khóa.",
                )
            if not has_registration_otp or registration_verified:
                raise HTTPException(
                    status_code=400,
                    detail="Tài khoản này không có quy trình OTP đăng ký đang chờ để mở lại.",
                )

        if requested_status in (AccountStatus.DISABLED, AccountStatus.LOCKED):
            check_last_admin_protection(db, user)

        previous_status = user.account_status
        user.account_status = requested_status
        db.add(AuditLog(
            user_id=actor_user_id,
            action="STUDENT_ACCOUNT_STATUS_CHANGED",
            entity_type="users",
            entity_id=str(user.user_id),
            details={
                "previous_status": previous_status.value,
                "new_status": requested_status.value,
            },
        ))
        db.commit()
        return {"id": student.id, "account_status": user.account_status.value}

    # 4. Lecturers
    @staticmethod
    def get_lecturers(db: Session) -> List[Dict[str, Any]]:
        query = (
            db.query(Lecturer, User, Department.department_name)
            .join(User, Lecturer.user_id == User.id)
            .join(Department, Lecturer.department_id == Department.id)
        )
        results = []
        for lec, u, d_name in query.all():
            results.append({
                "id": lec.id,
                "user_id": lec.user_id,
                "lecturer_code": lec.lecturer_code,
                "full_name": u.full_name,
                "email": u.email,
                "phone": u.phone,
                "department_id": lec.department_id,
                "department_name": d_name,
                "status": lec.status.value,
                "account_status": u.account_status.value,
                "created_at": lec.created_at,
            })
        return results

    @staticmethod
    def create_lecturer(db: Session, data: LecturerCreate) -> Dict[str, Any]:
        existing_user = db.query(User).filter(User.email == data.email.strip().lower()).first()
        if existing_user:
            raise HTTPException(status_code=400, detail=f"Email '{data.email}' đã được sử dụng.")
        existing_code = db.query(Lecturer).filter(Lecturer.lecturer_code == data.lecturer_code.strip()).first()
        if existing_code:
            raise HTTPException(status_code=400, detail=f"Mã giảng viên '{data.lecturer_code}' đã tồn tại.")
        dept = db.query(Department).filter(Department.id == data.department_id).first()
        if not dept:
            raise HTTPException(status_code=404, detail="Khoa không tồn tại.")
        if not dept.is_active:
            raise HTTPException(status_code=400, detail="Không thể tạo giảng viên thuộc khoa đã ngừng hoạt động.")

        role_lecturer = db.query(Role).filter(Role.role_name == "LECTURER").first()
        if not role_lecturer:
            raise HTTPException(status_code=500, detail="Thiếu vai trò LECTURER trong cơ sở dữ liệu.")

        user = User(
            email=data.email.strip().lower(),
            password_hash=get_password_hash(data.password),
            display_name=data.full_name.strip(),
            phone_number=data.phone.strip() if data.phone else None,
            account_status=AccountStatus.ACTIVE,
        )
        db.add(user)
        db.flush()

        db.add(UserRole(user_id=user.user_id, role_id=role_lecturer.id))

        lec = Lecturer(
            user_id=user.user_id,
            lecturer_code=data.lecturer_code.strip(),
            department_id=data.department_id,
            status=LecturerStatus(data.status),
        )
        db.add(lec)
        db.add(AuditLog(
            user_id=user.user_id,
            action="LECTURER_CREATED",
            entity_type="lecturers",
            entity_id=str(lec.lecturer_code),
            details={"email": user.email, "full_name": user.full_name, "department_id": data.department_id}
        ))
        db.commit()
        db.refresh(lec)

        return {
            "id": lec.id,
            "user_id": user.user_id,
            "lecturer_code": lec.lecturer_code,
            "full_name": user.full_name,
            "email": user.email,
            "phone": user.phone,
            "department_id": lec.department_id,
            "department_name": dept.department_name,
            "status": lec.status.value,
            "account_status": user.account_status.value,
        }

    @staticmethod
    def update_lecturer(db: Session, lecturer_id: int, data: LecturerUpdate) -> Dict[str, Any]:
        lec = db.query(Lecturer).filter(Lecturer.id == lecturer_id).first()
        if not lec:
            raise HTTPException(status_code=404, detail="Giảng viên không tồn tại.")
        user = lec.user

        if data.full_name is not None:
            full_name = data.full_name.strip()
            if not full_name:
                raise HTTPException(status_code=400, detail="Họ tên giảng viên không được để trống.")
            user.display_name = full_name
        if data.phone is not None:
            user.phone_number = data.phone.strip() if data.phone else None
        if data.department_id is not None:
            dept = db.query(Department).filter(Department.id == data.department_id).first()
            if not dept:
                raise HTTPException(status_code=404, detail="Khoa không tồn tại.")
            if not dept.is_active:
                raise HTTPException(status_code=400, detail="Không thể chuyển giảng viên sang khoa đã ngừng hoạt động.")
            lec.department_id = data.department_id
        if data.status is not None:
            lec.status = LecturerStatus(data.status)

        db.commit()
        db.refresh(lec)

        dept_name = lec.department.department_name if lec.department else ""
        return {
            "id": lec.id,
            "user_id": user.user_id,
            "lecturer_code": lec.lecturer_code,
            "full_name": user.full_name,
            "email": user.email,
            "phone": user.phone,
            "department_id": lec.department_id,
            "department_name": dept_name,
            "status": lec.status.value,
            "account_status": user.account_status.value,
        }

    @staticmethod
    def update_lecturer_account_status(
        db: Session, lecturer_id: int, data: LecturerAccountStatusUpdate
    ) -> Dict[str, Any]:
        lec = db.query(Lecturer).filter(Lecturer.id == lecturer_id).first()
        if not lec:
            raise HTTPException(status_code=404, detail="Giảng viên không tồn tại.")
        user = lec.user
        if data.account_status in ["DISABLED", "LOCKED"]:
            check_last_admin_protection(db, user)

        user.account_status = AccountStatus(data.account_status)
        db.commit()
        return {"id": lec.id, "account_status": user.account_status.value}

    # 5. Subjects
    @staticmethod
    def get_subjects(db: Session, department_id: Optional[int] = None) -> List[Dict[str, Any]]:
        query = db.query(Subject)
        if department_id:
            query = query.filter(Subject.departments.any(Department.id == department_id))
        results = []
        for sub in query.all():
            results.append({
                "id": sub.id,
                "subject_code": sub.subject_code,
                "subject_name": sub.subject_name,
                "credits": sub.credits,
                "description": sub.description,
                "is_active": sub.is_active,
                "department_ids": [d.id for d in sub.departments],
                "department_names": [d.department_name for d in sub.departments],
            })
        return results

    @staticmethod
    def create_subject(db: Session, data: SubjectCreate) -> Subject:
        existing = db.query(Subject).filter(Subject.subject_code == data.subject_code).first()
        if existing:
            raise HTTPException(status_code=400, detail=f"Mã môn học '{data.subject_code}' đã tồn tại.")
        values = data.model_dump()
        dept_ids = values.pop("department_ids", None)
        sub = Subject(**values)
        if dept_ids:
            depts = db.query(Department).filter(Department.id.in_(dept_ids)).all()
            sub.departments = depts
        db.add(sub)
        db.commit()
        db.refresh(sub)
        return sub

    @staticmethod
    def update_subject(db: Session, subject_id: int, data: SubjectUpdate) -> Subject:
        sub = db.query(Subject).filter(Subject.id == subject_id).first()
        if not sub:
            raise HTTPException(status_code=404, detail="Môn học không tồn tại.")
        updates = data.model_dump(exclude_unset=True)
        if "department_ids" in updates:
            dept_ids = updates.pop("department_ids")
            if dept_ids is not None:
                depts = db.query(Department).filter(Department.id.in_(dept_ids)).all()
                sub.departments = depts
            else:
                sub.departments = []
        for key, value in updates.items():
            setattr(sub, key, value)
        db.commit()
        db.refresh(sub)
        return sub

    # 6. Semesters & Classrooms
    @staticmethod
    def get_semesters(db: Session) -> List[Dict[str, Any]]:
        return [
            {
                "id": semester.id,
                "semester_code": semester.semester_code,
                "semester_name": semester.semester_name,
                "start_date": semester.start_date,
                "end_date": semester.end_date,
                "semester_status": semester.semester_status.value,
            }
            for semester in db.query(Semester).order_by(Semester.start_date.desc()).all()
        ]

    @staticmethod
    def create_semester(db: Session, data: SemesterCreate) -> Semester:
        if data.start_date > data.end_date:
            raise HTTPException(status_code=400, detail="Ngày bắt đầu học kỳ phải trước hoặc bằng ngày kết thúc.")
        existing = db.query(Semester).filter(Semester.semester_code == data.semester_code).first()
        if existing:
            raise HTTPException(status_code=400, detail=f"Mã học kỳ '{data.semester_code}' đã tồn tại.")
        values = data.model_dump()
        values["semester_status"] = SemesterStatus(values["semester_status"])
        sem = Semester(**values)
        db.add(sem)
        db.commit()
        db.refresh(sem)
        return sem

    @staticmethod
    def update_semester(db: Session, semester_id: int, data: SemesterUpdate) -> Semester:
        sem = db.query(Semester).filter(Semester.id == semester_id).first()
        if not sem:
            raise HTTPException(status_code=404, detail="Học kỳ không tồn tại.")
        updates = data.model_dump(exclude_unset=True)
        new_start = updates.get("start_date", sem.start_date)
        new_end = updates.get("end_date", sem.end_date)
        if new_start > new_end:
            raise HTTPException(status_code=400, detail="Ngày bắt đầu học kỳ phải trước hoặc bằng ngày kết thúc.")
        for key, value in updates.items():
            if key == "semester_status":
                value = SemesterStatus(value)
            setattr(sem, key, value)
        db.commit()
        db.refresh(sem)
        return sem

    @staticmethod
    def get_classrooms(db: Session) -> List[Dict[str, Any]]:
        return [
            {
                "id": room.id,
                "campus_code": room.campus_code,
                "building_code": room.building_code,
                "room_code": room.room_code,
                "capacity": room.capacity,
                "is_active": room.is_active,
            }
            for room in db.query(Classroom).all()
        ]

    @staticmethod
    def create_classroom(db: Session, data: ClassroomCreate) -> Classroom:
        if data.capacity <= 0:
            raise HTTPException(status_code=400, detail="Sức chứa phòng học phải lớn hơn 0.")
        existing = db.query(Classroom).filter(
            Classroom.campus_code == data.campus_code,
            Classroom.building_code == data.building_code,
            Classroom.room_code == data.room_code,
        ).first()
        if existing:
            raise HTTPException(status_code=400, detail=f"Phòng học '{data.room_code}' tại {data.building_code} ({data.campus_code}) đã tồn tại.")
        room = Classroom(**data.model_dump())
        db.add(room)
        db.commit()
        db.refresh(room)
        return room

    @staticmethod
    def update_classroom(db: Session, classroom_id: int, data: ClassroomUpdate) -> Classroom:
        room = db.query(Classroom).filter(Classroom.id == classroom_id).first()
        if not room:
            raise HTTPException(status_code=404, detail="Phòng học không tồn tại.")
        updates = data.model_dump(exclude_unset=True)
        if "capacity" in updates and updates["capacity"] <= 0:
            raise HTTPException(status_code=400, detail="Sức chứa phòng học phải lớn hơn 0.")
        if updates.get("capacity") is not None:
            scheduled_sections = (
                db.query(ClassSection)
                .join(Schedule, Schedule.class_section_id == ClassSection.id)
                .filter(Schedule.classroom_id == classroom_id, Schedule.schedule_status == ScheduleStatus.ACTIVE)
                .all()
            )
            for section in scheduled_sections:
                enrolled_count = db.query(func.count(Enrollment.id)).filter(
                    Enrollment.class_section_id == section.id,
                    Enrollment.enrollment_status == EnrollmentStatus.REGISTERED,
                ).scalar() or 0
                if updates["capacity"] < enrolled_count or (
                    section.max_capacity is not None and updates["capacity"] < section.max_capacity
                ):
                    raise HTTPException(
                        status_code=400,
                        detail="Sức chứa phòng không được nhỏ hơn sĩ số tối đa hoặc số sinh viên đã ghi danh của lớp đang xếp lịch.",
                    )
        for key, value in updates.items():
            setattr(room, key, value)
        db.commit()
        db.refresh(room)
        return room

    # 7. Class Sections
    @staticmethod
    def get_class_sections(
        db: Session,
        lecturer_id: Optional[int] = None,
        semester_id: Optional[int] = None,
        department_id: Optional[int] = None,
    ) -> List[Dict[str, Any]]:
        query = (
            db.query(ClassSection, Subject, Lecturer, User, Semester, Department)
            .join(Subject, ClassSection.subject_id == Subject.id)
            .join(Lecturer, ClassSection.lecturer_id == Lecturer.id)
            .join(User, Lecturer.user_id == User.id)
            .join(Semester, ClassSection.semester_id == Semester.id)
            .join(Department, Lecturer.department_id == Department.id)
        )
        if lecturer_id:
            query = query.filter(ClassSection.lecturer_id == lecturer_id)
        if semester_id:
            query = query.filter(ClassSection.semester_id == semester_id)
        if department_id:
            query = query.filter(Lecturer.department_id == department_id)

        results = []
        for cs, sub, lec, u, sem, dept in query.all():
            current_enrollment = db.query(func.count(Enrollment.id)).filter(
                Enrollment.class_section_id == cs.id,
                Enrollment.enrollment_status == EnrollmentStatus.REGISTERED,
            ).scalar() or 0
            results.append({
                "id": cs.id,
                "section_code": cs.section_code,
                "subject_id": cs.subject_id,
                "subject_code": sub.subject_code,
                "subject_name": sub.subject_name,
                "semester_id": cs.semester_id,
                "semester_name": sem.semester_name,
                "lecturer_id": cs.lecturer_id,
                "lecturer_name": u.full_name,
                "department_id": lec.department_id,
                "department_name": dept.department_name,
                "capacity": cs.max_capacity,
                "current_enrollment": current_enrollment,
                "status": cs.status.value,
                "created_at": cs.created_at
            })
        return results

    @staticmethod
    def create_class_section(db: Session, data: ClassSectionCreate) -> ClassSection:
        subject = db.query(Subject).filter(Subject.id == data.subject_id).first()
        semester = db.query(Semester).filter(Semester.id == data.semester_id).first()
        lecturer = db.query(Lecturer).filter(Lecturer.id == data.lecturer_id).first()
        if not subject or not semester or not lecturer:
            raise HTTPException(status_code=404, detail="Môn học, học kỳ hoặc giảng viên không tồn tại.")
        if not subject.is_active or lecturer.status != LecturerStatus.ACTIVE:
            raise HTTPException(status_code=400, detail="Chỉ có thể phân công môn học đang hoạt động và giảng viên đang công tác.")
        if semester.semester_status in [SemesterStatus.COMPLETED, SemesterStatus.CANCELLED]:
            raise HTTPException(status_code=400, detail="Không thể tạo lớp học phần cho học kỳ đã kết thúc hoặc bị hủy.")

        # Kiểm tra tính hợp lệ của tổ hợp Môn học - Khoa - Giảng viên
        subject_dept_ids = [d.id for d in subject.departments]
        if not subject_dept_ids:
            raise HTTPException(
                status_code=400,
                detail=f"Môn học '{subject.subject_name}' ({subject.subject_code}) chưa được phân công cho bất kỳ khoa nào. Vui lòng phân khoa cho môn học trước khi mở lớp học phần."
            )
        if lecturer.department_id not in subject_dept_ids:
            lecturer_dept_name = lecturer.department.department_name if lecturer.department else f"Khoa ID {lecturer.department_id}"
            allowed_dept_names = ", ".join(d.department_name for d in subject.departments)
            raise HTTPException(
                status_code=400,
                detail=f"Tổ hợp không hợp lệ: Giảng viên thuộc khoa '{lecturer_dept_name}', không thuộc khoa phụ trách môn học '{subject.subject_name}' (khoa hợp lệ: {allowed_dept_names})."
            )

        section_code = data.section_code.strip()
        existing = db.query(ClassSection).filter(
            ClassSection.semester_id == data.semester_id,
            ClassSection.section_code == section_code,
        ).first()
        if existing:
            raise HTTPException(status_code=400, detail=f"Mã lớp học phần '{section_code}' đã tồn tại.")
        values = data.model_dump()
        values["section_code"] = section_code
        values["max_capacity"] = values.pop("capacity")
        values["status"] = SectionStatus(values.pop("section_status"))
        cs = ClassSection(**values)
        db.add(cs)
        db.commit()
        db.refresh(cs)
        return cs

    @staticmethod
    def update_class_section(db: Session, section_id: int, data: ClassSectionUpdate) -> Dict[str, Any]:
        cs = db.query(ClassSection).filter(ClassSection.id == section_id).with_for_update().first()
        if not cs:
            raise HTTPException(status_code=404, detail="Lớp học phần không tồn tại.")
        
        updates = data.model_dump(exclude_unset=True)
        if "capacity" in updates:
            new_capacity = updates["capacity"]
            current_count = db.query(func.count(Enrollment.id)).filter(
                Enrollment.class_section_id == cs.id,
                Enrollment.enrollment_status == EnrollmentStatus.REGISTERED
            ).scalar() or 0
            if new_capacity is not None and new_capacity < current_count:
                raise HTTPException(
                    status_code=400,
                    detail=f"Sĩ số tối đa ({new_capacity}) không được nhỏ hơn số sinh viên hiện đang đăng ký ({current_count})."
                )
            if new_capacity is not None:
                room_capacity = (
                    db.query(func.min(Classroom.capacity))
                    .join(Schedule, Schedule.classroom_id == Classroom.id)
                    .filter(
                        Schedule.class_section_id == cs.id,
                        Schedule.schedule_status == ScheduleStatus.ACTIVE,
                    )
                    .scalar()
                )
                if room_capacity is not None and new_capacity > room_capacity:
                    raise HTTPException(status_code=400, detail="Sĩ số tối đa không được vượt quá sức chứa của phòng đã xếp lịch.")
            cs.max_capacity = new_capacity
        
        if "section_status" in updates:
            cs.status = SectionStatus(updates["section_status"])

        # Kiểm tra môn học và giảng viên nếu có cập nhật
        target_subject_id = updates.get("subject_id") or cs.subject_id
        target_lecturer_id = updates.get("lecturer_id") or cs.lecturer_id
        if "subject_id" in updates or "lecturer_id" in updates:
            target_sub = db.query(Subject).filter(Subject.id == target_subject_id).first()
            target_lec = db.query(Lecturer).filter(Lecturer.id == target_lecturer_id).first()
            if not target_sub or not target_lec:
                raise HTTPException(status_code=404, detail="Môn học hoặc giảng viên không tồn tại.")
            if not target_sub.is_active or target_lec.status != LecturerStatus.ACTIVE:
                raise HTTPException(status_code=400, detail="Chỉ có thể phân công môn học đang hoạt động và giảng viên đang công tác.")
            sub_dept_ids = [d.id for d in target_sub.departments]
            if not sub_dept_ids:
                raise HTTPException(
                    status_code=400,
                    detail=f"Môn học '{target_sub.subject_name}' ({target_sub.subject_code}) chưa được phân công cho bất kỳ khoa nào."
                )
            if target_lec.department_id not in sub_dept_ids:
                lec_dept_name = target_lec.department.department_name if target_lec.department else f"Khoa ID {target_lec.department_id}"
                allowed_dept_names = ", ".join(d.department_name for d in target_sub.departments)
                raise HTTPException(
                    status_code=400,
                    detail=f"Tổ hợp không hợp lệ: Giảng viên thuộc khoa '{lec_dept_name}', không thuộc khoa phụ trách môn học '{target_sub.subject_name}' (khoa hợp lệ: {allowed_dept_names})."
                )
            if "subject_id" in updates:
                cs.subject_id = updates["subject_id"]

        if "lecturer_id" in updates:
            lec = db.query(Lecturer).filter(Lecturer.id == updates["lecturer_id"]).first()
            if not lec:
                raise HTTPException(status_code=404, detail="Giảng viên không tồn tại.")
            if lec.status != LecturerStatus.ACTIVE:
                raise HTTPException(status_code=400, detail="Không thể phân công lớp học phần cho giảng viên đã ngừng công tác.")
            section_schedules = db.query(Schedule).filter(
                Schedule.class_section_id == cs.id,
                Schedule.schedule_status == ScheduleStatus.ACTIVE,
            ).all()
            for schedule in section_schedules:
                conflict = (
                    db.query(Schedule.id)
                    .join(ClassSection, Schedule.class_section_id == ClassSection.id)
                    .filter(
                        ClassSection.lecturer_id == lec.id,
                        ClassSection.id != cs.id,
                        Schedule.schedule_status == ScheduleStatus.ACTIVE,
                        Schedule.weekday == schedule.weekday,
                        Schedule.effective_from <= (schedule.effective_until or date.max),
                        or_(Schedule.effective_until.is_(None), Schedule.effective_until >= schedule.effective_from),
                        Schedule.starts_at < schedule.ends_at,
                        Schedule.ends_at > schedule.starts_at,
                    )
                    .first()
                )
                if conflict:
                    raise HTTPException(status_code=400, detail="Giảng viên đã có lịch dạy trùng với lịch của lớp học phần này.")
            cs.lecturer_id = updates["lecturer_id"]

        db.commit()
        db.refresh(cs)
        return {
            "id": cs.id,
            "section_code": cs.section_code,
            "capacity": cs.max_capacity,
            "status": cs.status.value,
            "lecturer_id": cs.lecturer_id,
            "subject_id": cs.subject_id,
        }

    # 8. Enrollments
    @staticmethod
    def get_enrollments(
        db: Session,
        class_section_id: Optional[int] = None,
        student_id: Optional[int] = None,
        lecturer_id: Optional[int] = None,
    ) -> List[Dict[str, Any]]:
        query = (
            db.query(Enrollment, Student, User, ClassSection, Subject)
            .join(Student, Enrollment.student_id == Student.id)
            .join(User, Student.user_id == User.id)
            .join(ClassSection, Enrollment.class_section_id == ClassSection.id)
            .join(Subject, ClassSection.subject_id == Subject.id)
        )
        if class_section_id:
            query = query.filter(Enrollment.class_section_id == class_section_id)
        if student_id:
            query = query.filter(Enrollment.student_id == student_id)
        if lecturer_id is not None:
            query = query.filter(ClassSection.lecturer_id == lecturer_id)
        
        results = []
        for en, st, u, cs, sub in query.order_by(Enrollment.id.desc()).all():
            results.append({
                "id": en.id,
                "student_id": en.student_id,
                "student_code": st.student_code,
                "student_name": u.full_name,
                "class_section_id": en.class_section_id,
                "section_code": cs.section_code,
                "subject_name": sub.subject_name,
                "enrollment_status": en.enrollment_status.value,
                "enrolled_at": en.enrolled_at.isoformat() if en.enrolled_at else None,
                "status_changed_at": en.status_changed_at.isoformat() if en.status_changed_at else None,
            })
        return results

    @staticmethod
    def update_enrollment_status(db: Session, enrollment_id: int, data: EnrollmentStatusUpdate) -> Dict[str, Any]:
        en = db.query(Enrollment).filter(Enrollment.id == enrollment_id).first()
        if not en:
            raise HTTPException(status_code=404, detail="Bản ghi đăng ký không tồn tại.")
        new_status = EnrollmentStatus(data.enrollment_status)
        if new_status == EnrollmentStatus.REGISTERED and en.enrollment_status != EnrollmentStatus.REGISTERED:
            raise HTTPException(
                status_code=400,
                detail="Hãy sử dụng thao tác ghi danh để đăng ký lại; thao tác này kiểm tra sĩ số và xung đột lịch.",
            )
        en.enrollment_status = new_status
        en.status_changed_at = datetime.now()
        db.commit()
        db.refresh(en)
        return {
            "id": en.id,
            "student_id": en.student_id,
            "class_section_id": en.class_section_id,
            "enrollment_status": en.enrollment_status.value,
            "status_changed_at": en.status_changed_at.isoformat()
        }

    @staticmethod
    def enroll_student(db: Session, current_user: User, data: EnrollmentCreate) -> Enrollment:
        roles = {ur.role.role_name for ur in current_user.user_roles if ur.role}
        if "ADMIN" not in roles:
            if not current_user.student:
                raise HTTPException(status_code=403, detail="Chỉ sinh viên hoặc quản trị viên mới được phép đăng ký học phần.")
            target_student_id = current_user.student.id
        else:
            target_student_id = data.student_id

        # Khóa pessimistic lock trên ClassSection để tránh race-condition vượt quá sĩ số
        section = db.query(ClassSection).filter(ClassSection.id == data.class_section_id).with_for_update().first()
        if not section:
            raise HTTPException(status_code=404, detail="Lớp học phần không tồn tại.")
        
        if section.status not in [SectionStatus.PLANNED, SectionStatus.OPEN]:
            raise HTTPException(
                status_code=400,
                detail=f"Lớp học phần đang ở trạng thái {section.status.value}, không tiếp nhận sinh viên đăng ký."
            )

        student = db.query(Student).filter(Student.id == target_student_id).first()
        if not student:
            raise HTTPException(status_code=404, detail="Sinh viên không tồn tại.")
        if student.student_status != AcademicStatus.ACTIVE:
            raise HTTPException(status_code=400, detail="Sinh viên không ở trạng thái ACTIVE, không được phép đăng ký học phần.")

        # Kiểm tra trùng đăng ký
        existing = db.query(Enrollment).filter(
            Enrollment.student_id == target_student_id,
            Enrollment.class_section_id == data.class_section_id
        ).first()
        if existing and existing.enrollment_status == EnrollmentStatus.REGISTERED:
            raise HTTPException(status_code=400, detail="Sinh viên đã đăng ký lớp học phần này trước đó.")

        enrolled_count = db.query(func.count(Enrollment.id)).filter(
            Enrollment.class_section_id == data.class_section_id,
            Enrollment.enrollment_status == EnrollmentStatus.REGISTERED,
        ).scalar() or 0
        capacity_limit = AcademicService._section_capacity_limit(db, section)
        if capacity_limit is not None and enrolled_count >= capacity_limit:
            raise HTTPException(status_code=400, detail=f"Lớp học phần đã đủ sĩ số tối đa ({capacity_limit} sinh viên).")

        # Kiểm tra xung đột lịch học của sinh viên
        new_schedules = db.query(Schedule).filter(
            Schedule.class_section_id == section.id,
            Schedule.schedule_status == ScheduleStatus.ACTIVE
        ).all()

        if new_schedules:
            enrolled_other_sections = (
                db.query(ClassSection)
                .join(Enrollment, ClassSection.id == Enrollment.class_section_id)
                .filter(
                    Enrollment.student_id == target_student_id,
                    Enrollment.enrollment_status == EnrollmentStatus.REGISTERED,
                    ClassSection.id != section.id,
                    ClassSection.semester_id == section.semester_id
                )
                .all()
            )
            other_sec_ids = [s.id for s in enrolled_other_sections]
            if other_sec_ids:
                existing_schedules = db.query(Schedule).filter(
                    Schedule.class_section_id.in_(other_sec_ids),
                    Schedule.schedule_status == ScheduleStatus.ACTIVE
                ).all()

                for ns in new_schedules:
                    for es in existing_schedules:
                        if ns.weekday == es.weekday:
                            ns_end = ns.effective_until or date.max
                            es_end = es.effective_until or date.max
                            dates_overlap = (ns.effective_from <= es_end) and (es.effective_from <= ns_end)
                            times_overlap = (ns.starts_at < es.ends_at) and (es.starts_at < ns.ends_at)
                            if dates_overlap and times_overlap:
                                conflict_sec = next((s for s in enrolled_other_sections if s.id == es.class_section_id), None)
                                sec_code = conflict_sec.section_code if conflict_sec else "khác"
                                raise HTTPException(
                                    status_code=400,
                                    detail=f"Trùng lịch học: Thứ {ns.weekday} ({ns.starts_at.strftime('%H:%M')} - {ns.ends_at.strftime('%H:%M')}) bị trùng với lớp học phần {sec_code} bạn đã đăng ký."
                                )

        if existing:
            existing.enrollment_status = EnrollmentStatus.REGISTERED
            existing.status_changed_at = datetime.now()
            enrollment = existing
        else:
            enrollment = Enrollment(
                student_id=target_student_id,
                class_section_id=data.class_section_id,
                enrollment_status=EnrollmentStatus.REGISTERED,
                created_by=current_user.user_id,
            )
            db.add(enrollment)
        db.commit()
        db.refresh(enrollment)
        return enrollment

    # 9. Schedules
    @staticmethod
    def create_schedule(db: Session, data: ScheduleCreate) -> Schedule:
        section = db.query(ClassSection).filter(ClassSection.id == data.class_section_id).first()
        if not section:
            raise HTTPException(status_code=404, detail="Lớp học phần không tồn tại.")
        if section.status not in [SectionStatus.PLANNED, SectionStatus.OPEN, SectionStatus.IN_PROGRESS]:
            raise HTTPException(status_code=400, detail="Không thể xếp lịch cho lớp học phần đã kết thúc hoặc bị hủy.")
        classroom = db.query(Classroom).filter(Classroom.id == data.classroom_id).first()
        if not classroom:
            raise HTTPException(status_code=404, detail="Phòng học không tồn tại.")
        if not classroom.is_active:
            raise HTTPException(status_code=400, detail="Không thể xếp lịch vào phòng học đã ngừng sử dụng.")
        enrolled_count = db.query(func.count(Enrollment.id)).filter(
            Enrollment.class_section_id == section.id,
            Enrollment.enrollment_status == EnrollmentStatus.REGISTERED,
        ).scalar() or 0
        if classroom.capacity < enrolled_count or (
            section.max_capacity is not None and classroom.capacity < section.max_capacity
        ):
            raise HTTPException(
                status_code=400,
                detail="Sức chứa phòng không đủ cho sĩ số tối đa hoặc số sinh viên đã ghi danh của lớp.",
            )

        if data.ends_at <= data.starts_at:
            raise HTTPException(status_code=400, detail="Thời gian kết thúc phải sau thời gian bắt đầu.")
        if data.effective_until and data.effective_until < data.effective_from:
            raise HTTPException(status_code=400, detail="Ngày hết hiệu lực phải sau hoặc bằng ngày bắt đầu.")

        # Kiểm tra trùng phòng học
        room_conflict = db.query(Schedule).filter(
            Schedule.classroom_id == data.classroom_id,
            Schedule.weekday == data.weekday,
            Schedule.schedule_status == ScheduleStatus.ACTIVE,
            Schedule.effective_from <= (data.effective_until or date.max),
            or_(Schedule.effective_until.is_(None), Schedule.effective_until >= data.effective_from),
            Schedule.starts_at < data.ends_at,
            Schedule.ends_at > data.starts_at,
        ).first()

        if room_conflict:
            raise HTTPException(
                status_code=400,
                detail=f"Xung đột lịch: Phòng học đã được xếp cho lớp học phần khác vào thứ {data.weekday} ({data.starts_at} - {data.ends_at})."
            )

        # Kiểm tra trùng lịch giảng viên
        lecturer_conflict = (
            db.query(Schedule)
            .join(ClassSection, Schedule.class_section_id == ClassSection.id)
            .filter(
                ClassSection.lecturer_id == section.lecturer_id,
                Schedule.weekday == data.weekday,
                Schedule.schedule_status == ScheduleStatus.ACTIVE,
                Schedule.effective_from <= (data.effective_until or date.max),
                or_(Schedule.effective_until.is_(None), Schedule.effective_until >= data.effective_from),
                Schedule.starts_at < data.ends_at,
                Schedule.ends_at > data.starts_at,
            ).first()
        )
        if lecturer_conflict:
            raise HTTPException(
                status_code=400,
                detail=f"Xung đột lịch: Giảng viên đã có lịch dạy lớp khác vào khung giờ này ({data.starts_at} - {data.ends_at})."
            )

        schedule = Schedule(**data.model_dump())
        db.add(schedule)
        db.commit()
        db.refresh(schedule)
        return schedule

    @staticmethod
    def update_schedule(
        db: Session,
        schedule_id: int,
        data: ScheduleUpdate,
        current_user: User
    ) -> Schedule:
        schedule = db.query(Schedule).filter(Schedule.id == schedule_id).with_for_update().first()
        if not schedule:
            raise HTTPException(status_code=404, detail="Lịch học không tồn tại.")
        
        roles = {ur.role.role_name for ur in current_user.user_roles if ur.role}
        if "ADMIN" not in roles:
            if not current_user.lecturer or schedule.class_section.lecturer_id != current_user.lecturer.id:
                raise HTTPException(
                    status_code=403,
                    detail="Bạn không có quyền điều chỉnh lịch học của lớp học phần không được phân công phụ trách."
                )

        old_values = {
            "classroom_id": schedule.classroom_id,
            "weekday": schedule.weekday,
            "starts_at": schedule.starts_at.isoformat(),
            "ends_at": schedule.ends_at.isoformat(),
            "effective_from": schedule.effective_from.isoformat(),
            "effective_until": schedule.effective_until.isoformat() if schedule.effective_until else None,
            "schedule_status": schedule.schedule_status.value
        }

        proposed_room = data.classroom_id if data.classroom_id is not None else schedule.classroom_id
        proposed_weekday = data.weekday if data.weekday is not None else schedule.weekday
        proposed_starts = data.starts_at if data.starts_at is not None else schedule.starts_at
        proposed_ends = data.ends_at if data.ends_at is not None else schedule.ends_at
        proposed_from = data.effective_from if data.effective_from is not None else schedule.effective_from
        proposed_until = data.effective_until if data.effective_until is not None else schedule.effective_until
        proposed_status = ScheduleStatus(data.schedule_status) if data.schedule_status is not None else schedule.schedule_status

        room = db.query(Classroom).filter(Classroom.id == proposed_room).first()
        if not room:
            raise HTTPException(status_code=404, detail="Phòng học không tồn tại.")
        if proposed_status == ScheduleStatus.ACTIVE and not room.is_active:
            raise HTTPException(status_code=400, detail="Không thể kích hoạt lịch tại phòng học đã ngừng sử dụng.")
        if proposed_status == ScheduleStatus.ACTIVE:
            section = schedule.class_section
            if section.status in [SectionStatus.CANCELLED, SectionStatus.COMPLETED]:
                raise HTTPException(status_code=400, detail="Không thể kích hoạt lịch của lớp học phần đã kết thúc hoặc bị hủy.")
            enrolled_count = db.query(func.count(Enrollment.id)).filter(
                Enrollment.class_section_id == section.id,
                Enrollment.enrollment_status == EnrollmentStatus.REGISTERED,
            ).scalar() or 0
            if room.capacity < enrolled_count or (
                section.max_capacity is not None and room.capacity < section.max_capacity
            ):
                raise HTTPException(
                    status_code=400,
                    detail="Sức chứa phòng không đủ cho sĩ số tối đa hoặc số sinh viên đã ghi danh của lớp.",
                )

        if proposed_ends <= proposed_starts:
            raise HTTPException(status_code=400, detail="Thời gian kết thúc phải sau thời gian bắt đầu.")
        if proposed_until and proposed_until < proposed_from:
            raise HTTPException(status_code=400, detail="Ngày hết hiệu lực phải sau hoặc bằng ngày bắt đầu.")

        if proposed_status == ScheduleStatus.ACTIVE:
            # Kiểm tra trùng phòng học
            room_conflict = db.query(Schedule).filter(
                Schedule.id != schedule.id,
                Schedule.classroom_id == proposed_room,
                Schedule.weekday == proposed_weekday,
                Schedule.schedule_status == ScheduleStatus.ACTIVE,
                Schedule.effective_from <= (proposed_until or date.max),
                or_(Schedule.effective_until.is_(None), Schedule.effective_until >= proposed_from),
                Schedule.starts_at < proposed_ends,
                Schedule.ends_at > proposed_starts,
            ).first()
            if room_conflict:
                raise HTTPException(
                    status_code=400,
                    detail=f"Xung đột lịch: Phòng học đã được xếp cho lớp học phần khác vào thứ {proposed_weekday} ({proposed_starts} - {proposed_ends})."
                )

            # Kiểm tra trùng lịch giảng viên
            lecturer_conflict = (
                db.query(Schedule)
                .join(ClassSection, Schedule.class_section_id == ClassSection.id)
                .filter(
                    Schedule.id != schedule.id,
                    ClassSection.lecturer_id == schedule.class_section.lecturer_id,
                    Schedule.weekday == proposed_weekday,
                    Schedule.schedule_status == ScheduleStatus.ACTIVE,
                    Schedule.effective_from <= (proposed_until or date.max),
                    or_(Schedule.effective_until.is_(None), Schedule.effective_until >= proposed_from),
                    Schedule.starts_at < proposed_ends,
                    Schedule.ends_at > proposed_starts,
                ).first()
            )
            if lecturer_conflict:
                raise HTTPException(
                    status_code=400,
                    detail=f"Xung đột lịch: Giảng viên đã có lịch dạy lớp khác vào khung giờ này ({proposed_starts} - {proposed_ends})."
                )

        schedule.classroom_id = proposed_room
        schedule.weekday = proposed_weekday
        schedule.starts_at = proposed_starts
        schedule.ends_at = proposed_ends
        schedule.effective_from = proposed_from
        schedule.effective_until = proposed_until
        schedule.schedule_status = proposed_status

        new_values = {
            "classroom_id": schedule.classroom_id,
            "weekday": schedule.weekday,
            "starts_at": schedule.starts_at.isoformat(),
            "ends_at": schedule.ends_at.isoformat(),
            "effective_from": schedule.effective_from.isoformat(),
            "effective_until": schedule.effective_until.isoformat() if schedule.effective_until else None,
            "schedule_status": schedule.schedule_status.value
        }

        # Ghi log lịch sử thay đổi lịch học
        log = ScheduleChangeLog(
            schedule_id=schedule.id,
            changed_by_user_id=current_user.id,
            change_reason=data.change_reason or "Cập nhật thông tin lịch học",
            before_data=old_values,
            after_data=new_values,
        )
        db.add(log)
        db.commit()
        db.refresh(schedule)
        return schedule

    @staticmethod
    def get_schedules(
        db: Session,
        lecturer_id: Optional[int] = None,
        department_id: Optional[int] = None,
        semester_id: Optional[int] = None,
        subject_id: Optional[int] = None,
    ) -> List[Dict[str, Any]]:
        query = (
            db.query(
                Schedule,
                ClassSection,
                Subject,
                Classroom,
                Lecturer,
                User,
                Department,
                Semester,
            )
            .join(ClassSection, Schedule.class_section_id == ClassSection.id)
            .join(Subject, ClassSection.subject_id == Subject.id)
            .join(Classroom, Schedule.classroom_id == Classroom.id)
            .join(Lecturer, ClassSection.lecturer_id == Lecturer.id)
            .join(User, Lecturer.user_id == User.id)
            .join(Department, Lecturer.department_id == Department.id)
            .join(Semester, ClassSection.semester_id == Semester.id)
        )
        if lecturer_id is not None:
            query = query.filter(ClassSection.lecturer_id == lecturer_id)
        if department_id is not None:
            query = query.filter(Lecturer.department_id == department_id)
        if semester_id is not None:
            query = query.filter(ClassSection.semester_id == semester_id)
        if subject_id is not None:
            query = query.filter(ClassSection.subject_id == subject_id)

        return [
            {
                "id": schedule.id,
                "class_section_id": schedule.class_section_id,
                "section_code": section.section_code,
                "subject_id": subject.id,
                "subject_name": subject.subject_name,
                "semester_id": section.semester_id,
                "semester_name": semester.semester_name,
                "lecturer_id": section.lecturer_id,
                "lecturer_name": user.full_name,
                "department_id": lecturer.department_id,
                "department_name": department.department_name,
                "classroom_id": schedule.classroom_id,
                "room_code": classroom.room_code,
                "building_code": classroom.building_code,
                "weekday": schedule.weekday,
                "starts_at": schedule.starts_at.isoformat(),
                "ends_at": schedule.ends_at.isoformat(),
                "effective_from": schedule.effective_from.isoformat(),
                "effective_until": schedule.effective_until.isoformat() if schedule.effective_until else None,
                "schedule_status": schedule.schedule_status.value,
            }
            for schedule, section, subject, classroom, lecturer, user, department, semester
            in query.order_by(Schedule.weekday, Schedule.starts_at).all()
        ]

    @staticmethod
    def log_schedule_change(
        db: Session,
        current_user: User,
        data: ScheduleChangeLogCreate
    ) -> ScheduleChangeLog:
        schedule = db.query(Schedule).filter(Schedule.id == data.schedule_id).with_for_update().first()
        if not schedule:
            raise HTTPException(status_code=404, detail="Lịch học không tồn tại.")

        roles = {ur.role.role_name for ur in current_user.user_roles if ur.role}
        if "ADMIN" not in roles:
            if not current_user.lecturer or schedule.class_section.lecturer_id != current_user.lecturer.id:
                raise HTTPException(
                    status_code=403,
                    detail="Bạn không có quyền điều chỉnh lịch học của lớp học phần không thuộc quyền phụ trách."
                )

        old_values = {
            "classroom_id": schedule.classroom_id,
            "starts_at": schedule.starts_at.isoformat(),
            "ends_at": schedule.ends_at.isoformat(),
        }
        new_values = dict(old_values)

        target_classroom_id = data.new_classroom_id if data.new_classroom_id is not None else schedule.classroom_id
        target_starts_at = data.new_starts_at if data.new_starts_at is not None else schedule.starts_at
        target_ends_at = data.new_ends_at if data.new_ends_at is not None else schedule.ends_at

        if target_ends_at <= target_starts_at:
            raise HTTPException(status_code=400, detail="Thời gian kết thúc phải sau thời gian bắt đầu.")

        # Kiểm tra xung đột phòng học
        room_conflict = db.query(Schedule).filter(
            Schedule.id != schedule.id,
            Schedule.classroom_id == target_classroom_id,
            Schedule.weekday == schedule.weekday,
            Schedule.schedule_status == ScheduleStatus.ACTIVE,
            Schedule.effective_from <= (schedule.effective_until or date.max),
            or_(Schedule.effective_until.is_(None), Schedule.effective_until >= schedule.effective_from),
            Schedule.starts_at < target_ends_at,
            Schedule.ends_at > target_starts_at,
        ).first()
        if room_conflict:
            raise HTTPException(
                status_code=400,
                detail=f"Xung đột lịch: Phòng học đã có lớp khác sử dụng vào thứ {schedule.weekday} ({target_starts_at} - {target_ends_at})."
            )

        # Kiểm tra xung đột giảng viên
        lecturer_conflict = (
            db.query(Schedule)
            .join(ClassSection, Schedule.class_section_id == ClassSection.id)
            .filter(
                Schedule.id != schedule.id,
                ClassSection.lecturer_id == schedule.class_section.lecturer_id,
                Schedule.weekday == schedule.weekday,
                Schedule.schedule_status == ScheduleStatus.ACTIVE,
                Schedule.effective_from <= (schedule.effective_until or date.max),
                or_(Schedule.effective_until.is_(None), Schedule.effective_until >= schedule.effective_from),
                Schedule.starts_at < target_ends_at,
                Schedule.ends_at > target_starts_at,
            ).first()
        )
        if lecturer_conflict:
            raise HTTPException(
                status_code=400,
                detail=f"Xung đột lịch: Giảng viên đã có lịch dạy lớp khác vào khung giờ này ({target_starts_at} - {target_ends_at})."
            )

        if data.new_classroom_id is not None:
            schedule.classroom_id = data.new_classroom_id
            new_values["classroom_id"] = data.new_classroom_id
        if data.new_starts_at is not None:
            schedule.starts_at = data.new_starts_at
            new_values["starts_at"] = data.new_starts_at.isoformat()
        if data.new_ends_at is not None:
            schedule.ends_at = data.new_ends_at
            new_values["ends_at"] = data.new_ends_at.isoformat()
        
        if new_values == old_values:
            raise HTTPException(status_code=400, detail="Cần thay đổi phòng hoặc thời gian để ghi nhận điều chỉnh.")

        log = ScheduleChangeLog(
            schedule_id=data.schedule_id,
            changed_by_user_id=current_user.id,
            change_reason=data.reason,
            before_data=old_values,
            after_data=new_values,
        )
        db.add(log)
        db.commit()
        db.refresh(log)
        return log


academic_service = AcademicService()
