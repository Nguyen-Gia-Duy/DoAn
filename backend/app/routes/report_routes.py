from datetime import datetime
from typing import Optional
from fastapi import APIRouter, Depends, Query, Response, UploadFile, File, Form, HTTPException
from sqlalchemy.orm import Session
from backend.app.core.database import get_db
from backend.app.core.dependencies import get_current_user, require_roles
from backend.app.services.report_service import report_service
from backend.app.models.user import User

router = APIRouter(prefix="", tags=["Báo cáo & Xuất nhập dữ liệu CSV"])


@router.get("/reports/attendance", summary="Báo cáo điểm danh chi tiết", dependencies=[Depends(require_roles(["ADMIN", "LECTURER"]))])
def get_attendance_report(
    semester_id: Optional[int] = None,
    section_id: Optional[int] = None,
    subject_id: Optional[int] = None,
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

    return report_service.get_attendance_report(
        db=db,
        semester_id=semester_id,
        section_id=section_id,
        subject_id=subject_id,
        student_id=student_id,
        lecturer_id=lecturer_id
    )


@router.get("/reports/export-csv", summary="Xuất báo cáo điểm danh ra file CSV", dependencies=[Depends(require_roles(["ADMIN", "LECTURER"]))])
def export_attendance_csv(
    semester_id: Optional[int] = None,
    section_id: Optional[int] = None,
    subject_id: Optional[int] = None,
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

    csv_content = report_service.export_attendance_csv(
        db=db,
        semester_id=semester_id,
        section_id=section_id,
        subject_id=subject_id,
        student_id=student_id,
        lecturer_id=lecturer_id
    )

    filename = f"bao_cao_diem_danh_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv"
    return Response(
        content=csv_content.encode('utf-8-sig'),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f"attachment; filename={filename}"}
    )


@router.get("/students/csv-template", summary="Tải file CSV mẫu để import danh sách sinh viên", dependencies=[Depends(require_roles(["ADMIN"]))])
def get_students_csv_template():
    csv_content = report_service.get_students_csv_template()
    return Response(
        content=csv_content.encode('utf-8-sig'),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": "attachment; filename=mau_import_sinh_vien.csv"}
    )


@router.post("/students/import-csv", summary="Import sinh viên hàng loạt từ file CSV", dependencies=[Depends(require_roles(["ADMIN"]))])
async def import_students_csv(
    file: UploadFile = File(...),
    dry_run: bool = Form(default=False),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    contents = await file.read()
    try:
        csv_text = contents.decode("utf-8-sig")
    except UnicodeDecodeError:
        try:
            csv_text = contents.decode("latin-1")
        except Exception:
            raise HTTPException(status_code=400, detail="Không thể giải mã file CSV. Vui lòng lưu file ở định dạng UTF-8.")

    return report_service.import_students_csv(
        db=db,
        csv_text=csv_text,
        dry_run=dry_run,
        actor_user_id=current_user.id
    )
