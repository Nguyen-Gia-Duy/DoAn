from fastapi import APIRouter, Depends, Request
from sqlalchemy.orm import Session
from backend.app.core.database import get_db
from backend.app.core.dependencies import get_current_user, require_roles
from backend.app.controllers.attendance_controller import attendance_controller
from backend.app.schemas.attendance import (
    FaceRegisterRequest, FaceChallengeRequest, FaceProfileRejectRequest,
    FaceProfileUpdateRequest, VerifyPoseRequest, AttendanceSessionCreate, FaceCheckInRequest,
    AttendanceAdjustmentCreate
)
from backend.app.models.user import User

router = APIRouter(prefix="", tags=["Điểm danh & Nhận diện Khuôn mặt AI"])

# Biometric Face Registration
@router.post("/face-profiles/challenge", summary="Phát hành challenge PAD dùng một lần", dependencies=[Depends(require_roles(["STUDENT"]))])
def create_face_challenge(
    data: FaceChallengeRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return attendance_controller.create_face_challenge(current_user, data, db)

@router.post("/face-profiles/register", summary="Đăng ký hồ sơ sinh trắc học khuôn mặt đa góc (Trực diện, Trái, Phải)", dependencies=[Depends(require_roles(["STUDENT"]))])
def register_face(
    request: Request,
    data: FaceRegisterRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    return attendance_controller.register_face(request, current_user, data, db)

@router.post("/face-profiles/update", summary="Cập nhật hồ sơ khuôn mặt sau khi xác thực lại", dependencies=[Depends(require_roles(["STUDENT"]))])
def update_face(
    request: Request,
    data: FaceProfileUpdateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return attendance_controller.update_face(request, current_user, data, db)

@router.post("/face-profiles/verify-pose", summary="Phân tích góc quay và chất lượng ảnh tức thời cho auto-capture", dependencies=[Depends(get_current_user)])
def verify_pose(data: VerifyPoseRequest, current_user: User = Depends(get_current_user)):
    return attendance_controller.verify_pose(current_user, data.image_base64)

@router.get("/face-profiles", summary="Danh sách hồ sơ khuôn mặt sinh viên", dependencies=[Depends(require_roles(["ADMIN", "LECTURER"]))])
def list_face_profiles(status: str | None = None, current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return attendance_controller.get_face_profiles(status, current_user, db)

@router.post("/face-profiles/{face_profile_id}/approve", summary="Phê duyệt hồ sơ khuôn mặt", dependencies=[Depends(require_roles(["ADMIN", "LECTURER"]))])
def approve_face_profile(face_profile_id: int, db: Session = Depends(get_db)):
    return attendance_controller.approve_face_profile(face_profile_id, db)

@router.post("/face-profiles/{face_profile_id}/reject", summary="Yêu cầu sinh viên chụp lại khuôn mặt", dependencies=[Depends(require_roles(["ADMIN", "LECTURER"]))])
def reject_face_profile(face_profile_id: int, data: FaceProfileRejectRequest, current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return attendance_controller.reject_face_profile(face_profile_id, current_user, data.reason, db)

@router.delete("/face-profiles/revoke", summary="Thu hồi sự đồng ý và hủy kích hoạt hồ sơ sinh trắc học", dependencies=[Depends(require_roles(["STUDENT"]))])
def revoke_face(
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    return attendance_controller.revoke_face(request, current_user, db)

@router.get("/face-profiles/status", summary="Kiểm tra trạng thái hồ sơ khuôn mặt của tôi", dependencies=[Depends(require_roles(["STUDENT"]))])
def get_face_status(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return attendance_controller.get_face_status(current_user, db)

# Attendance Session Management
@router.get("/attendance-sessions", summary="Danh sách phiên điểm danh", dependencies=[Depends(require_roles(["ADMIN", "LECTURER"]))])
def list_sessions(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return attendance_controller.get_sessions(current_user, db)

@router.post("/attendance-sessions/open", summary="Giảng viên mở phiên điểm danh", dependencies=[Depends(require_roles(["LECTURER"]))])
def open_session(
    data: AttendanceSessionCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    return attendance_controller.open_session(current_user, data, db)

@router.post("/attendance-sessions/{session_id}/close", summary="Giảng viên đóng phiên điểm danh", dependencies=[Depends(require_roles(["LECTURER"]))])
def close_session(
    session_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    return attendance_controller.close_session(current_user, session_id, db)

# Face Check-in
@router.post("/attendance-records/challenge", summary="Phát hành challenge cho phiên và lượt điểm danh hiện tại", dependencies=[Depends(require_roles(["STUDENT"]))])
def create_attendance_challenge(
    data: FaceChallengeRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if not data.session_code:
        from fastapi import HTTPException
        raise HTTPException(status_code=422, detail="Cần cung cấp mã phiên điểm danh.")
    return attendance_controller.create_face_challenge(current_user, data, db)

@router.post("/attendance-records/check-in-face", summary="Sinh viên điểm danh bằng camera nhận diện AI", dependencies=[Depends(require_roles(["STUDENT"]))])
def check_in(
    request: Request,
    data: FaceCheckInRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    return attendance_controller.check_in(request, current_user, data, db)

# Attendance Records & Adjustment
@router.get("/attendance-sessions/{session_id}/records", summary="Xem kết quả điểm danh của phiên học", dependencies=[Depends(require_roles(["ADMIN", "LECTURER"]))])
def get_session_records(session_id: int, current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return attendance_controller.get_session_records(session_id, current_user, db)

@router.get("/attendance-records/me", summary="Lịch sử điểm danh của sinh viên hiện tại", dependencies=[Depends(require_roles(["STUDENT"]))])
def get_my_attendance_history(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return attendance_controller.get_student_history(current_user, db)

@router.post("/attendance-adjustments", summary="Điều chỉnh trạng thái điểm danh thủ công", dependencies=[Depends(require_roles(["ADMIN", "LECTURER"]))])
def adjust_attendance(
    data: AttendanceAdjustmentCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    return attendance_controller.adjust_attendance(current_user, data, db)
