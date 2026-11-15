import pytest
from datetime import datetime, date, time, timedelta, timezone
from types import SimpleNamespace
from sqlalchemy import create_engine, event
from sqlalchemy.dialects.mysql import BIGINT
from sqlalchemy.ext.compiler import compiles
from sqlalchemy.sql.functions import Function
from sqlalchemy.orm import Session
from fastapi import HTTPException

from backend.app.core.database import Base
from backend.app.core.security import (
    create_access_token, decode_access_token, hash_otp, verify_otp_hash,
    verify_password, get_password_hash
)
from backend.app.services.report_service import sanitize_csv_cell
from backend.app.services.academic_service import check_last_admin_protection, academic_service
from backend.app.models.user import User, AccountStatus
from backend.app.models.role import Role
from backend.app.models.user_role import UserRole
from backend.app.models.student import Student, AcademicStatus
from backend.app.models.department import Department
from backend.app.models.administrative_class import AdministrativeClass
from backend.app.models.subject import Subject
from backend.app.models.semester import Semester, SemesterStatus
from backend.app.models.classroom import Classroom
from backend.app.models.class_section import ClassSection, SectionStatus
from backend.app.models.lecturer import Lecturer, LecturerStatus
from backend.app.models.enrollment import Enrollment, EnrollmentStatus
from backend.app.models.schedule import Schedule, ScheduleStatus
from backend.app.models.attendance_session import AttendanceSession, SessionStatus
from backend.app.models.attendance_record import AttendanceRecord, AttendanceStatus, AttendanceSource
from backend.app.schemas.academic import EnrollmentCreate, ScheduleCreate, ScheduleUpdate
from backend.app.routes import academic_routes


@compiles(BIGINT, "sqlite")
def compile_mysql_bigint_as_sqlite_integer(type_, compiler, **kwargs):
    return "INTEGER"


@compiles(Function, "sqlite")
def compile_mysql_timestamp_as_sqlite(element, compiler, **kwargs):
    if element.name.lower() == "current_timestamp":
        return "CURRENT_TIMESTAMP"
    return compiler.visit_function(element, **kwargs)


@event.listens_for(Session, "before_flush")
def set_sqlite_timestamps(session, flush_context, instances):
    if session.bind.dialect.name != "sqlite":
        return
    now = datetime.now(timezone.utc).replace(tzinfo=None)
    for instance in session.new.union(session.dirty):
        for field in ("created_at", "updated_at"):
            if hasattr(instance, field) and getattr(instance, field) is None:
                setattr(instance, field, now)


def test_jwt_creation_and_expiration():
    """Kiểm tra tạo JWT token và giải mã payload"""
    data = {"sub": "123", "username": "admin", "roles": ["ADMIN"]}
    token = create_access_token(data, expires_delta=timedelta(minutes=30))
    decoded = decode_access_token(token)
    assert decoded is not None
    assert decoded["sub"] == "123"
    assert decoded["username"] == "admin"
    assert "ADMIN" in decoded["roles"]


def test_otp_hmac_hashing_and_verification():
    """Kiểm tra cơ chế hash OTP bằng SHA-256 HMAC (không lưu plaintext)"""
    otp = "481920"
    otp_hash = hash_otp(otp)
    assert otp_hash != otp
    assert verify_otp_hash(otp, otp_hash) is True
    assert verify_otp_hash("000000", otp_hash) is False


def test_password_bcrypt():
    """Kiểm tra hash và xác thực mật khẩu Bcrypt"""
    raw_pwd = "MySecretPassword@123"
    hashed = get_password_hash(raw_pwd)
    assert verify_password(raw_pwd, hashed) is True
    assert verify_password("WrongPassword", hashed) is False


def test_csv_injection_sanitization():
    """Kiểm tra làm sạch lỗ hổng CSV Formula Injection (DDE attack)"""
    assert sanitize_csv_cell("=cmd|' /C calc'!A0") == "'=cmd|' /C calc'!A0"
    assert sanitize_csv_cell("+12345") == "'+12345"
    assert sanitize_csv_cell("-999") == "'-999"
    assert sanitize_csv_cell("@SUM(A1:A10)") == "'@SUM(A1:A10)"
    assert sanitize_csv_cell("\tTAB_INJECTION") == "'\tTAB_INJECTION"
    assert sanitize_csv_cell("  =1+1") == "'  =1+1"
    assert sanitize_csv_cell("Nguyễn Văn An") == "Nguyễn Văn An"
    assert sanitize_csv_cell(None) == ""


@pytest.fixture
def memory_db():
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)
    with Session(engine) as session:
        # Tạo roles
        admin_role = Role(role_name="ADMIN", description="Quản trị viên")
        lecturer_role = Role(role_name="LECTURER", description="Giảng viên")
        student_role = Role(role_name="STUDENT", description="Sinh viên")
        session.add_all([admin_role, lecturer_role, student_role])
        session.flush()

        # Tạo khoa & lớp hành chính
        dept = Department(department_code="CNTT", department_name="Khoa Công nghệ Thông tin")
        session.add(dept)
        session.flush()

        ac = AdministrativeClass(class_code="CNTT01", class_name="Lớp CNTT 1", department_id=dept.id, is_active=True)
        session.add(ac)

        # Tạo môn học, học kỳ, phòng học
        sub = Subject(subject_code="IT101", subject_name="Lập trình Python", credits=3, is_active=True)
        sub.departments = [dept]
        sem = Semester(semester_code="HK1-2026", semester_name="Học kỳ 1 2026-2027", start_date=date(2026, 9, 1), end_date=date(2027, 1, 15), semester_status=SemesterStatus.ACTIVE)
        room = Classroom(campus_code="CS1", building_code="A1", room_code="A1-101", capacity=40, is_active=True)
        session.add_all([sub, sem, room])
        session.flush()

        yield session


def test_protect_last_admin(memory_db):
    """Kiểm tra không thể khóa/vô hiệu hóa admin duy nhất trong hệ thống"""
    admin_role = memory_db.query(Role).filter(Role.role_name == "ADMIN").first()
    admin_user = User(
        email="admin@test.com",
        password_hash=get_password_hash("Admin@123"),
        display_name="Quản trị viên hệ thống",
        account_status=AccountStatus.ACTIVE,
    )
    memory_db.add(admin_user)
    memory_db.flush()
    memory_db.add(UserRole(user_id=admin_user.user_id, role_id=admin_role.id))
    memory_db.commit()

    with pytest.raises(HTTPException) as exc_info:
        check_last_admin_protection(memory_db, admin_user)
    assert exc_info.value.status_code == 400
    assert "Quản trị viên (ADMIN) duy nhất" in exc_info.value.detail


def test_enrollment_capacity_and_schedule_conflict(memory_db):
    """Kiểm tra ràng buộc sĩ số tối đa và phát hiện xung đột lịch học khi sinh viên đăng ký"""
    dept = memory_db.query(Department).first()
    ac = memory_db.query(AdministrativeClass).first()
    sub = memory_db.query(Subject).first()
    sem = memory_db.query(Semester).first()
    room = memory_db.query(Classroom).first()
    student_role = memory_db.query(Role).filter(Role.role_name == "STUDENT").first()
    lecturer_role = memory_db.query(Role).filter(Role.role_name == "LECTURER").first()

    # Giảng viên
    lec_user = User(email="lec@test.com", password_hash=get_password_hash("Lec@123"), display_name="Thầy Nam", account_status=AccountStatus.ACTIVE)
    memory_db.add(lec_user)
    memory_db.flush()
    memory_db.add(UserRole(user_id=lec_user.user_id, role_id=lecturer_role.id))
    lecturer = Lecturer(user_id=lec_user.user_id, lecturer_code="GV001", department_id=dept.id, status=LecturerStatus.ACTIVE)
    memory_db.add(lecturer)
    memory_db.flush()

    # Sinh viên
    st_user = User(email="st@test.com", password_hash=get_password_hash("St@123"), display_name="Sinh viên Hùng", account_status=AccountStatus.ACTIVE)
    memory_db.add(st_user)
    memory_db.flush()
    memory_db.add(UserRole(user_id=st_user.user_id, role_id=student_role.id))
    student = Student(user_id=st_user.user_id, student_code="SV001", administrative_class_id=ac.id, student_status=AcademicStatus.ACTIVE)
    memory_db.add(student)
    memory_db.flush()

    # Lớp học phần 1: Sĩ số tối đa = 1
    sec1 = ClassSection(
        section_code="IT101-01",
        subject_id=sub.id,
        semester_id=sem.id,
        lecturer_id=lecturer.id,
        max_capacity=1,
        status=SectionStatus.OPEN,
    )
    # Lớp học phần 2: Sĩ số tối đa = 10
    sec2 = ClassSection(
        section_code="IT101-02",
        subject_id=sub.id,
        semester_id=sem.id,
        lecturer_id=lecturer.id,
        max_capacity=10,
        status=SectionStatus.OPEN,
    )
    memory_db.add_all([sec1, sec2])
    memory_db.flush()

    # Xếp lịch học thứ Hai 08:00 - 10:00 cho Lớp 1
    sch1 = Schedule(
        class_section_id=sec1.id,
        classroom_id=room.id,
        weekday=1,
        starts_at=time(8, 0),
        ends_at=time(10, 0),
        effective_from=date(2026, 9, 1),
        schedule_status=ScheduleStatus.ACTIVE,
    )
    # Xếp lịch học thứ Hai 09:00 - 11:00 cho Lớp 2 (Trùng 09:00 - 10:00 thứ Hai)
    sch2 = Schedule(
        class_section_id=sec2.id,
        classroom_id=room.id,
        weekday=1,
        starts_at=time(9, 0),
        ends_at=time(11, 0),
        effective_from=date(2026, 9, 1),
        schedule_status=ScheduleStatus.ACTIVE,
    )
    memory_db.add_all([sch1, sch2])
    memory_db.commit()

    # Sinh viên đăng ký lớp 1: Thành công
    enrollment1 = academic_service.enroll_student(
        memory_db,
        current_user=st_user,
        data=EnrollmentCreate(student_id=student.id, class_section_id=sec1.id)
    )
    assert enrollment1.enrollment_status == EnrollmentStatus.REGISTERED

    # Sinh viên đăng ký lớp 2: Thất bại do trùng thời khóa biểu thứ Hai
    with pytest.raises(HTTPException) as exc_conflict:
        academic_service.enroll_student(
            memory_db,
            current_user=st_user,
            data=EnrollmentCreate(student_id=student.id, class_section_id=sec2.id)
        )
    assert exc_conflict.value.status_code == 400
    assert "Trùng lịch học" in exc_conflict.value.detail

    # Sinh viên 2 đăng ký lớp 1: Thất bại do đã đủ sĩ số tối đa (1 sinh viên)
    st_user2 = User(email="st2@test.com", password_hash=get_password_hash("St2@123"), display_name="Sinh viên Lan", account_status=AccountStatus.ACTIVE)
    memory_db.add(st_user2)
    memory_db.flush()
    memory_db.add(UserRole(user_id=st_user2.user_id, role_id=student_role.id))
    student2 = Student(user_id=st_user2.user_id, student_code="SV002", administrative_class_id=ac.id, student_status=AcademicStatus.ACTIVE)
    memory_db.add(student2)
    memory_db.commit()

    with pytest.raises(HTTPException) as exc_cap:
        academic_service.enroll_student(
            memory_db,
            current_user=st_user2,
            data=EnrollmentCreate(student_id=student2.id, class_section_id=sec1.id)
        )
    assert exc_cap.value.status_code == 400
    assert "đã đủ sĩ số tối đa" in exc_cap.value.detail


def test_class_section_department_subject_lecturer_validation(memory_db):
    """Kiểm tra ràng buộc tổ hợp Môn học - Khoa - Giảng viên khi tạo và cập nhật lớp học phần"""
    from backend.app.schemas.academic import ClassSectionCreate, ClassSectionUpdate

    dept_cntt = memory_db.query(Department).filter(Department.department_code == "CNTT").first()
    dept_dtvt = Department(department_code="DTVT", department_name="Khoa Điện tử Viễn thông")
    memory_db.add(dept_dtvt)
    memory_db.flush()

    sem = memory_db.query(Semester).first()
    lecturer_role = memory_db.query(Role).filter(Role.role_name == "LECTURER").first()

    # Giảng viên CNTT
    u_cntt = User(email="gv_cntt@test.com", password_hash="hash", display_name="GV CNTT", account_status=AccountStatus.ACTIVE)
    memory_db.add(u_cntt)
    memory_db.flush()
    memory_db.add(UserRole(user_id=u_cntt.user_id, role_id=lecturer_role.id))
    lec_cntt = Lecturer(user_id=u_cntt.user_id, lecturer_code="GV_CNTT_01", department_id=dept_cntt.id, status=LecturerStatus.ACTIVE)
    memory_db.add(lec_cntt)

    # Giảng viên DTVT
    u_dtvt = User(email="gv_dtvt@test.com", password_hash="hash", display_name="GV DTVT", account_status=AccountStatus.ACTIVE)
    memory_db.add(u_dtvt)
    memory_db.flush()
    memory_db.add(UserRole(user_id=u_dtvt.user_id, role_id=lecturer_role.id))
    lec_dtvt = Lecturer(user_id=u_dtvt.user_id, lecturer_code="GV_DTVT_01", department_id=dept_dtvt.id, status=LecturerStatus.ACTIVE)
    memory_db.add(lec_dtvt)
    memory_db.flush()

    # 1. Môn học chưa được phân khoa
    sub_unassigned = Subject(subject_code="UNASSIGNED", subject_name="Môn Chưa Phân Khoa", credits=2, is_active=True)
    memory_db.add(sub_unassigned)
    memory_db.flush()

    with pytest.raises(HTTPException) as exc_unassigned:
        academic_service.create_class_section(
            memory_db,
            ClassSectionCreate(
                section_code="TEST-UN-01",
                subject_id=sub_unassigned.id,
                semester_id=sem.id,
                lecturer_id=lec_cntt.id,
            )
        )
    assert exc_unassigned.value.status_code == 400
    assert "chưa được phân công cho bất kỳ khoa nào" in exc_unassigned.value.detail

    # 2. Môn học thuộc khoa CNTT, nhưng gán cho giảng viên khoa DTVT -> Từ chối
    sub_cntt = Subject(subject_code="CS101", subject_name="Cấu trúc dữ liệu", credits=3, is_active=True)
    sub_cntt.departments = [dept_cntt]
    memory_db.add(sub_cntt)
    memory_db.flush()

    with pytest.raises(HTTPException) as exc_mismatch:
        academic_service.create_class_section(
            memory_db,
            ClassSectionCreate(
                section_code="TEST-CS-01",
                subject_id=sub_cntt.id,
                semester_id=sem.id,
                lecturer_id=lec_dtvt.id,
            )
        )
    assert exc_mismatch.value.status_code == 400
    assert "Tổ hợp không hợp lệ" in exc_mismatch.value.detail

    # 3. Gán đúng giảng viên khoa CNTT -> Thành công
    sec = academic_service.create_class_section(
        memory_db,
        ClassSectionCreate(
            section_code="TEST-CS-01",
            subject_id=sub_cntt.id,
            semester_id=sem.id,
            lecturer_id=lec_cntt.id,
        )
    )
    assert sec.id is not None
    assert sec.section_code == "TEST-CS-01"

    # 4. Cập nhật đổi sang giảng viên khoa khác (DTVT) -> Bị từ chối
    with pytest.raises(HTTPException) as exc_up_mismatch:
        academic_service.update_class_section(
            memory_db,
            sec.id,
            ClassSectionUpdate(lecturer_id=lec_dtvt.id)
        )
    assert exc_up_mismatch.value.status_code == 400
    assert "Tổ hợp không hợp lệ" in exc_up_mismatch.value.detail

    # 5. Môn dùng chung cả 2 khoa CNTT và DTVT
    sub_shared = Subject(subject_code="SHARED101", subject_name="Toán rời rạc", credits=3, is_active=True)
    sub_shared.departments = [dept_cntt, dept_dtvt]
    memory_db.add(sub_shared)
    memory_db.flush()

    # Cả giảng viên CNTT lẫn giảng viên DTVT đều có thể dạy môn dùng chung này
    sec_shared_cntt = academic_service.create_class_section(
        memory_db,
        ClassSectionCreate(
            section_code="SHARED-01",
            subject_id=sub_shared.id,
            semester_id=sem.id,
            lecturer_id=lec_cntt.id,
        )
    )
    assert sec_shared_cntt.id is not None

    sec_shared_dtvt = academic_service.create_class_section(
        memory_db,
        ClassSectionCreate(
            section_code="SHARED-02",
            subject_id=sub_shared.id,
            semester_id=sem.id,
            lecturer_id=lec_dtvt.id,
        )
    )
    assert sec_shared_dtvt.id is not None


def test_schedule_filter_keeps_lecturer_scope_and_allows_admin_filter(monkeypatch):
    calls = []

    def capture_filters(lecturer_id, db, department_id, semester_id, subject_id):
        calls.append((lecturer_id, db, department_id, semester_id, subject_id))
        return []

    monkeypatch.setattr(academic_routes.academic_controller, "get_schedules", capture_filters)
    requested_filters = {
        "department_id": 2,
        "semester_id": 3,
        "subject_id": 4,
        "lecturer_id": 99,
    }

    lecturer_user = SimpleNamespace(
        user_roles=[SimpleNamespace(role=SimpleNamespace(role_name="LECTURER"))],
        lecturer=SimpleNamespace(id=17),
    )
    db = object()
    academic_routes.list_schedules(
        **requested_filters,
        current_user=lecturer_user,
        db=db,
    )
    assert calls[-1] == (17, db, 2, 3, 4)

    admin_user = SimpleNamespace(
        user_roles=[SimpleNamespace(role=SimpleNamespace(role_name="ADMIN"))],
        lecturer=None,
    )
    academic_routes.list_schedules(
        **requested_filters,
        current_user=admin_user,
        db=db,
    )
    assert calls[-1] == (99, db, 2, 3, 4)


def test_schedule_creation_rejects_room_and_lecturer_conflicts(memory_db):
    department = memory_db.query(Department).first()
    subject = memory_db.query(Subject).first()
    semester = memory_db.query(Semester).first()
    room_one = memory_db.query(Classroom).first()
    room_two = Classroom(
        campus_code="CS1",
        building_code="A1",
        room_code="A1-102",
        capacity=40,
        is_active=True,
    )
    lecturer_users = [
        User(email=f"schedule-lecturer-{number}@test.com", password_hash="hash", display_name=f"GV {number}", account_status=AccountStatus.ACTIVE)
        for number in (1, 2)
    ]
    memory_db.add_all([room_two, *lecturer_users])
    memory_db.flush()
    lecturers = [
        Lecturer(
            user_id=user.user_id,
            lecturer_code=f"GV_SCHEDULE_{number}",
            department_id=department.id,
            status=LecturerStatus.ACTIVE,
        )
        for number, user in enumerate(lecturer_users, start=1)
    ]
    memory_db.add_all(lecturers)
    memory_db.flush()
    sections = [
        ClassSection(
            section_code=f"SCHEDULE-{number}",
            subject_id=subject.id,
            semester_id=semester.id,
            lecturer_id=lecturer.id,
            status=SectionStatus.OPEN,
        )
        for number, lecturer in enumerate([lecturers[0], lecturers[1], lecturers[0]], start=1)
    ]
    memory_db.add_all(sections)
    memory_db.flush()

    base_schedule = {
        "weekday": 1,
        "starts_at": time(9, 0),
        "ends_at": time(10, 0),
        "effective_from": date(2026, 9, 1),
        "effective_until": date(2027, 1, 15),
    }
    academic_service.create_schedule(
        memory_db,
        ScheduleCreate(
            class_section_id=sections[0].id,
            classroom_id=room_one.id,
            **base_schedule,
        ),
    )

    with pytest.raises(HTTPException) as room_conflict:
        academic_service.create_schedule(
            memory_db,
            ScheduleCreate(
                class_section_id=sections[1].id,
                classroom_id=room_one.id,
                **base_schedule,
            ),
        )
    assert room_conflict.value.status_code == 400
    assert "Phòng học đã được xếp" in room_conflict.value.detail

    with pytest.raises(HTTPException) as lecturer_conflict:
        academic_service.create_schedule(
            memory_db,
            ScheduleCreate(
                class_section_id=sections[2].id,
                classroom_id=room_two.id,
                **base_schedule,
            ),
        )
    assert lecturer_conflict.value.status_code == 400
    assert "Giảng viên đã có lịch dạy" in lecturer_conflict.value.detail
