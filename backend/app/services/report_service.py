import io
import csv
from datetime import datetime, date
from typing import List, Dict, Any, Optional
from sqlalchemy.orm import Session
from sqlalchemy import func, or_
from fastapi import HTTPException
from backend.app.models.attendance_record import AttendanceRecord, AttendanceStatus
from backend.app.models.attendance_session import AttendanceSession, SessionStatus
from backend.app.models.class_section import ClassSection
from backend.app.models.subject import Subject
from backend.app.models.semester import Semester
from backend.app.models.student import Student, AcademicStatus
from backend.app.models.administrative_class import AdministrativeClass
from backend.app.models.user import User, AccountStatus
from backend.app.models.role import Role
from backend.app.models.user_role import UserRole
from backend.app.core.security import get_password_hash
from backend.app.models.audit_log import AuditLog


def sanitize_csv_cell(value: Any) -> str:
    """Ngăn chặn lỗ hổng CSV/Excel Formula Injection (DDE attack) bằng cách escape ký tự đặc biệt đầu dòng."""
    if value is None:
        return ""
    text = str(value)
    first_non_whitespace = text.lstrip(" \t\r\n")[:1]
    if text[:1] in ("\t", "\r", "\n") or first_non_whitespace in ("=", "+", "-", "@"):
        return f"'{text}"
    return text


class ReportService:

    @staticmethod
    def get_attendance_report(
        db: Session,
        semester_id: Optional[int] = None,
        section_id: Optional[int] = None,
        subject_id: Optional[int] = None,
        student_id: Optional[int] = None,
        lecturer_id: Optional[int] = None,
    ) -> List[Dict[str, Any]]:
        query = (
            db.query(
                AttendanceRecord, AttendanceSession, ClassSection, Subject, Semester, Student, User
            )
            .join(AttendanceSession, AttendanceRecord.attendance_session_id == AttendanceSession.id)
            .join(ClassSection, AttendanceSession.class_section_id == ClassSection.id)
            .join(Subject, ClassSection.subject_id == Subject.id)
            .join(Semester, ClassSection.semester_id == Semester.id)
            .join(Student, AttendanceRecord.student_id == Student.id)
            .join(User, Student.user_id == User.id)
            .filter(AttendanceSession.session_status != SessionStatus.CANCELLED)
        )

        if semester_id:
            query = query.filter(ClassSection.semester_id == semester_id)
        if section_id:
            query = query.filter(ClassSection.id == section_id)
        if subject_id:
            query = query.filter(ClassSection.subject_id == subject_id)
        if student_id:
            query = query.filter(Student.id == student_id)
        if lecturer_id:
            query = query.filter(ClassSection.lecturer_id == lecturer_id)

        rows = query.order_by(AttendanceSession.session_date.desc(), Student.student_code.asc()).all()
        results = []
        for rec, ses, sec, sub, sem, st, u in rows:
            results.append({
                "record_id": rec.id,
                "session_code": ses.session_code,
                "session_date": ses.session_date.isoformat(),
                "semester_name": sem.semester_name,
                "section_code": sec.section_code,
                "subject_code": sub.subject_code,
                "subject_name": sub.subject_name,
                "student_code": st.student_code,
                "student_name": u.full_name,
                "attendance_status": rec.attendance_status.value,
                "recognition_status": rec.recognition_status.value,
                "similarity_score": float(rec.similarity_score) if rec.similarity_score is not None else None,
                "attendance_source": rec.attendance_source.value,
                "marked_at": rec.marked_at.strftime("%H:%M:%S %d/%m/%Y") if rec.marked_at else "",
            })
        return results

    @classmethod
    def export_attendance_csv(
        cls,
        db: Session,
        semester_id: Optional[int] = None,
        section_id: Optional[int] = None,
        subject_id: Optional[int] = None,
        student_id: Optional[int] = None,
        lecturer_id: Optional[int] = None,
    ) -> str:
        report_data = cls.get_attendance_report(
            db, semester_id, section_id, subject_id, student_id, lecturer_id
        )

        output = io.StringIO()
        # Ghi UTF-8 BOM để Excel hiển thị đúng tiếng Việt có dấu
        output.write('\ufeff')
        writer = csv.writer(output, delimiter=',', quoting=csv.QUOTE_MINIMAL)

        # Header
        headers = [
            "Mã phiên", "Ngày học", "Học kỳ", "Lớp học phần", "Mã môn", "Tên môn học",
            "Mã sinh viên", "Họ và tên", "Trạng thái", "Phương thức", "Điểm tương đồng AI", "Thời gian ghi nhận"
        ]
        writer.writerow(headers)

        # Rows với Formula Injection Sanitization
        for r in report_data:
            sim_str = f"{r['similarity_score']:.2f}" if r["similarity_score"] is not None else ""
            status_map = {
                "PRESENT": "Có mặt",
                "LATE": "Đi muộn",
                "ABSENT": "Vắng mặt",
                "EXCUSED": "Có phép",
                "NEEDS_REVIEW": "Cần xem xét"
            }
            row = [
                sanitize_csv_cell(r["session_code"]),
                sanitize_csv_cell(r["session_date"]),
                sanitize_csv_cell(r["semester_name"]),
                sanitize_csv_cell(r["section_code"]),
                sanitize_csv_cell(r["subject_code"]),
                sanitize_csv_cell(r["subject_name"]),
                sanitize_csv_cell(r["student_code"]),
                sanitize_csv_cell(r["student_name"]),
                sanitize_csv_cell(status_map.get(r["attendance_status"], r["attendance_status"])),
                sanitize_csv_cell(r["attendance_source"]),
                sanitize_csv_cell(sim_str),
                sanitize_csv_cell(r["marked_at"]),
            ]
            writer.writerow(row)

        return output.getvalue()

    @staticmethod
    def get_students_csv_template() -> str:
        output = io.StringIO()
        output.write('\ufeff')
        writer = csv.writer(output, delimiter=',')
        writer.writerow(["Mã sinh viên", "Họ và tên", "Email", "Mã lớp hành chính", "Ngày sinh (YYYY-MM-DD)", "Số điện thoại", "Mật khẩu khởi tạo"])
        writer.writerow(["B21DCCN001", "Nguyễn Văn An", "an.nv@student.edu.vn", "CNTT-K15", "2003-05-15", "0912345678", "Student@123"])
        writer.writerow(["B21DCCN002", "Trần Thị Bích", "bich.tt@student.edu.vn", "CNTT-K15", "2003-08-20", "0987654321", "Student@123"])
        return output.getvalue()

    @staticmethod
    def import_students_csv(db: Session, csv_text: str, dry_run: bool = False, actor_user_id: int = 1) -> Dict[str, Any]:
        reader = csv.reader(io.StringIO(csv_text.strip()))
        rows = list(reader)
        if not rows:
            raise HTTPException(status_code=400, detail="File CSV không có nội dung.")

        # Lấy header
        header = [h.strip().lower() for h in rows[0]]
        data_rows = rows[1:]

        # Mapping cột
        def find_col(aliases):
            for i, h in enumerate(header):
                if any(alias in h for alias in aliases):
                    return i
            return -1

        col_code = find_col(["mã sinh viên", "student_code", "mssv", "mã sv"])
        col_name = find_col(["họ và tên", "full_name", "họ tên", "tên"])
        col_email = find_col(["email"])
        col_class = find_col(["mã lớp hành chính", "class_code", "lớp hành chính", "lớp"])
        col_dob = find_col(["ngày sinh", "date_of_birth", "dob"])
        col_phone = find_col(["số điện thoại", "phone", "sđt"])
        col_pwd = find_col(["mật khẩu", "password", "pass"])

        if col_code == -1 or col_name == -1 or col_email == -1 or col_class == -1:
            raise HTTPException(
                status_code=400,
                detail="Cấu trúc file CSV không hợp lệ. Cần chứa các cột: Mã sinh viên, Họ và tên, Email, Mã lớp hành chính."
            )

        role_student = db.query(Role).filter(Role.role_name == "STUDENT").first()

        results_errors = []
        valid_students = []

        # Cache lớp hành chính
        classes_cache = {c.class_code.lower(): c for c in db.query(AdministrativeClass).all()}
        existing_emails = {u.email.lower() for u in db.query(User.email).all()}
        existing_codes = {s.student_code.lower() for s in db.query(Student.student_code).all()}

        for idx, row in enumerate(data_rows, start=2):
            if not any(row):
                continue
            student_code = row[col_code].strip() if len(row) > col_code else ""
            full_name = row[col_name].strip() if len(row) > col_name else ""
            email = row[col_email].strip().lower() if len(row) > col_email else ""
            class_code = row[col_class].strip() if len(row) > col_class else ""
            dob_str = row[col_dob].strip() if col_dob != -1 and len(row) > col_dob else ""
            phone = row[col_phone].strip() if col_phone != -1 and len(row) > col_phone else None
            pwd = row[col_pwd].strip() if col_pwd != -1 and len(row) > col_pwd else "Student@123"

            row_errors = []
            if not student_code:
                row_errors.append("Mã sinh viên không được trống")
            elif student_code.lower() in existing_codes:
                row_errors.append(f"Mã sinh viên '{student_code}' đã tồn tại")

            if not full_name:
                row_errors.append("Họ và tên không được trống")

            if not email or "@" not in email:
                row_errors.append("Email không hợp lệ")
            elif email in existing_emails:
                row_errors.append(f"Email '{email}' đã được đăng ký")

            admin_class = classes_cache.get(class_code.lower())
            if not admin_class:
                row_errors.append(f"Lớp hành chính '{class_code}' không tồn tại trong hệ thống")

            dob = None
            if dob_str:
                for fmt in ("%Y-%m-%d", "%d/%m/%Y", "%d-%m-%Y"):
                    try:
                        dob = datetime.strptime(dob_str, fmt).date()
                        break
                    except ValueError:
                        pass
                if not dob:
                    row_errors.append(f"Định dạng ngày sinh '{dob_str}' không hợp lệ (hỗ trợ YYYY-MM-DD hoặc DD/MM/YYYY)")

            if len(pwd) < 6:
                row_errors.append("Mật khẩu phải từ 6 ký tự trở lên")

            if row_errors:
                results_errors.append({"row": idx, "student_code": student_code, "errors": row_errors})
            else:
                existing_codes.add(student_code.lower())
                existing_emails.add(email)
                valid_students.append({
                    "student_code": student_code,
                    "full_name": full_name,
                    "email": email,
                    "administrative_class_id": admin_class.id,
                    "date_of_birth": dob,
                    "phone": phone,
                    "password": pwd
                })

        if dry_run or results_errors:
            return {
                "dry_run": dry_run,
                "total_rows": len(data_rows),
                "valid_count": len(valid_students),
                "error_count": len(results_errors),
                "errors": results_errors,
                "success": len(results_errors) == 0
            }

        # Thực hiện insert hàng loạt
        created_count = 0
        for item in valid_students:
            user = User(
                email=item["email"],
                password_hash=get_password_hash(item["password"]),
                display_name=item["full_name"],
                phone_number=item["phone"],
                account_status=AccountStatus.ACTIVE,
            )
            db.add(user)
            db.flush()

            if role_student:
                db.add(UserRole(user_id=user.user_id, role_id=role_student.id))

            st = Student(
                user_id=user.user_id,
                student_code=item["student_code"],
                administrative_class_id=item["administrative_class_id"],
                date_of_birth=item["date_of_birth"],
                student_status=AcademicStatus.ACTIVE,
            )
            db.add(st)
            created_count += 1

        db.add(AuditLog(
            user_id=actor_user_id,
            action="STUDENTS_BATCH_IMPORTED_CSV",
            entity_type="students",
            entity_id=str(created_count),
            details={"imported_count": created_count}
        ))
        db.commit()

        return {
            "dry_run": False,
            "total_rows": len(data_rows),
            "valid_count": created_count,
            "error_count": 0,
            "errors": [],
            "success": True,
            "message": f"Nhập dữ liệu thành công {created_count} sinh viên từ file CSV."
        }


report_service = ReportService()
