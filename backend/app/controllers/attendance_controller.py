from fastapi import Request
from sqlalchemy.orm import Session
from backend.app.services.attendance_service import attendance_service
from backend.app.services.face_service import face_service
from backend.app.schemas.attendance import (
    FaceRegisterRequest, FaceChallengeRequest, AttendanceSessionCreate,
    FaceProfileUpdateRequest, FaceCheckInRequest, AttendanceAdjustmentCreate
)
from backend.app.models.user import User

class AttendanceController:

    # Biometric Face Registration
    @staticmethod
    def register_face(request: Request, current_user: User, data: FaceRegisterRequest, db: Session):
        if not current_user.student:
            from fastapi import HTTPException
            raise HTTPException(status_code=400, detail="Chỉ tài khoản sinh viên mới được đăng ký khuôn mặt.")
        ip = request.client.host if request.client else None
        return face_service.register_face_profile(
            db=db,
            student_id=current_user.student.id,
            challenge_id=data.challenge_id,
            challenge_frames=data.challenge_frames,
            consent_biometric=data.consent_biometric,
            user_id=current_user.id,
            ip_address=ip
        )

    @staticmethod
    def update_face(request: Request, current_user: User, data: FaceProfileUpdateRequest, db: Session):
        if not current_user.student:
            from fastapi import HTTPException
            raise HTTPException(status_code=400, detail="Chỉ tài khoản sinh viên mới được cập nhật khuôn mặt.")
        ip = request.client.host if request.client else None
        return face_service.update_face_profile(
            db=db,
            student_id=current_user.student.id,
            challenge_id=data.challenge_id,
            challenge_frames=data.challenge_frames,
            consent_biometric=data.consent_biometric,
            current_password=data.current_password,
            user_id=current_user.id,
            ip_address=ip,
        )

    @staticmethod
    def create_face_challenge(current_user: User, data: FaceChallengeRequest, db: Session):
        if not current_user.student:
            from fastapi import HTTPException
            raise HTTPException(status_code=400, detail="Chỉ sinh viên mới được yêu cầu challenge.")
        if data.session_code:
            return attendance_service.create_face_challenge(
                db,
                current_user.id,
                current_user.student.id,
                data.session_code,
            )
        if data.purpose == "UPDATE":
            return face_service.create_update_challenge(
                db, current_user.id, current_user.student.id
            )
        return face_service.create_registration_challenge(
            db, current_user.id, current_user.student.id
        )

    @staticmethod
    def verify_pose(current_user: User, image_base64: str):
        client_id = f"user_{current_user.id}"
        return face_service.analyze_live_pose(image_base64, client_id)

    @staticmethod
    def revoke_face(request: Request, current_user: User, db: Session):
        if not current_user.student:
            from fastapi import HTTPException
            raise HTTPException(status_code=400, detail="Chỉ sinh viên mới có thể thu hồi dữ liệu khuôn mặt.")
        ip = request.client.host if request.client else None
        return face_service.revoke_face_profile(db, current_user.student.id, current_user.id, ip)

    @staticmethod
    def get_face_status(current_user: User, db: Session):
        if not current_user.student:
            return {"registered": False, "profile": None}
        return face_service.get_face_profile_status(db, current_user.student.id)

    @staticmethod
    def get_face_profiles(status: str | None, current_user: User, db: Session):
        roles = {user_role.role.role_name for user_role in current_user.user_roles}
        if "ADMIN" in roles:
            lecturer_id = None
        elif "LECTURER" in roles and current_user.lecturer:
            lecturer_id = current_user.lecturer.id
        else:
            from fastapi import HTTPException
            raise HTTPException(status_code=403, detail="Không tìm thấy quyền giảng viên hợp lệ.")
        return face_service.get_face_profiles(db, status, lecturer_id)

    @staticmethod
    def approve_face_profile(face_profile_id: int, db: Session):
        return face_service.approve_face_profile(db, face_profile_id)

    @staticmethod
    def reject_face_profile(face_profile_id: int, current_user: User, reason: str, db: Session):
        roles = {user_role.role.role_name for user_role in current_user.user_roles}
        if "ADMIN" in roles:
            lecturer_id = None
        elif "LECTURER" in roles and current_user.lecturer:
            lecturer_id = current_user.lecturer.id
        else:
            from fastapi import HTTPException
            raise HTTPException(status_code=403, detail="Không tìm thấy quyền giảng viên hợp lệ.")
        return face_service.reject_face_profile(
            db, face_profile_id, current_user.id, reason, lecturer_id
        )

    # Attendance Session
    @staticmethod
    def open_session(current_user: User, data: AttendanceSessionCreate, db: Session):
        if not current_user.lecturer:
            from fastapi import HTTPException
            raise HTTPException(status_code=400, detail="Chỉ tài khoản giảng viên mới được mở phiên điểm danh.")
        return attendance_service.open_session(db, current_user.lecturer.id, current_user.id, data)

    @staticmethod
    def close_session(current_user: User, session_id: int, db: Session):
        if not current_user.lecturer:
            from fastapi import HTTPException
            raise HTTPException(status_code=400, detail="Chỉ giảng viên phụ trách mới được đóng phiên.")
        return attendance_service.close_session(
            db, current_user.lecturer.id, session_id, current_user.id
        )

    # Face Check-in
    @staticmethod
    def check_in(request: Request, current_user: User, data: FaceCheckInRequest, db: Session):
        if not current_user.student:
            from fastapi import HTTPException
            raise HTTPException(status_code=400, detail="Chỉ tài khoản sinh viên mới được thực hiện điểm danh.")
        ip = request.client.host if request.client else None
        return attendance_service.check_in_by_face(
            db=db,
            session_id=data.session_id,
            session_code=data.session_code,
            student_id=current_user.student.id,
            challenge_id=data.challenge_id,
            challenge_frames=data.challenge_frames,
            device_info=data.device_info or "Web Camera",
            ip_address=ip
        )

    # Session Records & Adjustments
    @staticmethod
    def get_sessions(current_user: User, db: Session):
        roles = {user_role.role.role_name for user_role in current_user.user_roles}
        if "ADMIN" in roles:
            lecturer_id = None
        elif current_user.lecturer:
            lecturer_id = current_user.lecturer.id
        else:
            from fastapi import HTTPException
            raise HTTPException(status_code=403, detail="Không tìm thấy hồ sơ giảng viên.")
        return attendance_service.get_sessions(db, lecturer_id)

    @staticmethod
    def get_session_records(session_id: int, current_user: User, db: Session):
        roles = {user_role.role.role_name for user_role in current_user.user_roles}
        if "ADMIN" in roles:
            lecturer_id = None
        elif current_user.lecturer:
            lecturer_id = current_user.lecturer.id
        else:
            from fastapi import HTTPException
            raise HTTPException(status_code=403, detail="Không tìm thấy hồ sơ giảng viên.")
        return attendance_service.get_session_records(db, session_id, lecturer_id)

    @staticmethod
    def get_student_history(current_user: User, db: Session):
        if not current_user.student:
            from fastapi import HTTPException
            raise HTTPException(status_code=400, detail="Không tìm thấy hồ sơ sinh viên.")
        return attendance_service.get_student_history(db, current_user.student.id)

    @staticmethod
    def adjust_attendance(current_user: User, data: AttendanceAdjustmentCreate, db: Session):
        roles = {user_role.role.role_name for user_role in current_user.user_roles}
        if "ADMIN" in roles:
            lecturer_id = None
        elif current_user.lecturer:
            lecturer_id = current_user.lecturer.id
        else:
            from fastapi import HTTPException
            raise HTTPException(status_code=403, detail="Không tìm thấy hồ sơ giảng viên.")
        return attendance_service.adjust_attendance(db, current_user.id, data, lecturer_id)

attendance_controller = AttendanceController()
