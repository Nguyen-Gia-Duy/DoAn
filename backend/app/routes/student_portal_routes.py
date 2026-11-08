from datetime import date

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from backend.app.core.database import get_db
from backend.app.core.dependencies import get_current_user, require_roles
from backend.app.models.user import User
from backend.app.services.student_portal_service import student_portal_service


router = APIRouter(prefix="/student/me", tags=["Cổng thông tin sinh viên"])


def _student_or_forbidden(current_user: User):
    if not current_user.student:
        raise HTTPException(status_code=403, detail="Không tìm thấy hồ sơ sinh viên.")
    return current_user.student


@router.get("/courses", dependencies=[Depends(require_roles(["STUDENT"]))])
def get_my_courses(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return student_portal_service.get_courses(db, _student_or_forbidden(current_user))


@router.get("/attendance-sessions", dependencies=[Depends(require_roles(["STUDENT"]))])
def get_my_attendance_sessions(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return student_portal_service.get_attendance_sessions(
        db,
        _student_or_forbidden(current_user),
    )


@router.get("/schedule", dependencies=[Depends(require_roles(["STUDENT"]))])
def get_my_schedule(
    date_from: date | None = Query(default=None),
    date_until: date | None = Query(default=None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if date_from and date_until and date_until < date_from:
        raise HTTPException(status_code=400, detail="Ngày kết thúc phải sau hoặc bằng ngày bắt đầu.")
    if date_from and date_until and (date_until - date_from).days > 366:
        raise HTTPException(status_code=400, detail="Khoảng ngày không được vượt quá 366 ngày.")
    return student_portal_service.get_schedule(
        db,
        _student_or_forbidden(current_user),
        date_from=date_from,
        date_until=date_until,
    )
