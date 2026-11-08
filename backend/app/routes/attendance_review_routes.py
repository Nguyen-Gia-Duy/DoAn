from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from backend.app.core.database import check_attendance_review_schema, get_db
from backend.app.core.dependencies import get_current_user, require_roles
from backend.app.models.user import User
from backend.app.schemas.attendance_review import (
    AttendanceReviewCreate,
    AttendanceReviewDecision,
)
from backend.app.services.attendance_review_service import attendance_review_service


router = APIRouter(prefix="/attendance-reviews", tags=["Đề nghị xem xét điểm danh"])


def require_review_schema():
    ready, missing = check_attendance_review_schema()
    if not ready:
        raise HTTPException(
            status_code=503,
            detail={
                "message": "Quy trình đề nghị xem xét chưa sẵn sàng; cần áp dụng migration 0004.",
                "missing_schema": missing,
            },
        )


@router.get(
    "/me",
    dependencies=[Depends(require_roles(["STUDENT"])), Depends(require_review_schema)],
)
def list_my_attendance_reviews(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if not current_user.student:
        raise HTTPException(status_code=403, detail="Không tìm thấy hồ sơ sinh viên.")
    return attendance_review_service.get_requests(db, student_id=current_user.student.id)


@router.post(
    "/me",
    dependencies=[Depends(require_roles(["STUDENT"])), Depends(require_review_schema)],
)
def create_attendance_review(
    data: AttendanceReviewCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if not current_user.student:
        raise HTTPException(status_code=403, detail="Không tìm thấy hồ sơ sinh viên.")
    return attendance_review_service.create_request(db, current_user.student, data)


@router.get(
    "",
    dependencies=[Depends(require_roles(["ADMIN", "LECTURER"])), Depends(require_review_schema)],
)
def list_attendance_reviews(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    roles = {user_role.role.role_name for user_role in current_user.user_roles if user_role.role}
    if "ADMIN" in roles:
        return attendance_review_service.get_requests(db)
    if not current_user.lecturer:
        raise HTTPException(status_code=403, detail="Không tìm thấy hồ sơ giảng viên.")
    return attendance_review_service.get_requests(db, lecturer_id=current_user.lecturer.id)


@router.post(
    "/{request_id}/decision",
    dependencies=[Depends(require_roles(["ADMIN", "LECTURER"])), Depends(require_review_schema)],
)
def decide_attendance_review(
    request_id: int,
    data: AttendanceReviewDecision,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    roles = {user_role.role.role_name for user_role in current_user.user_roles if user_role.role}
    lecturer_id = None
    if "ADMIN" not in roles:
        if not current_user.lecturer:
            raise HTTPException(status_code=403, detail="Không tìm thấy hồ sơ giảng viên.")
        lecturer_id = current_user.lecturer.id
    return attendance_review_service.decide(
        db,
        request_id,
        current_user,
        data,
        lecturer_id=lecturer_id,
    )
