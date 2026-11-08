from fastapi import Request
from sqlalchemy.orm import Session
from backend.app.schemas.auth import (
    ChangePasswordRequest, ProfileUpdateRequest, RegisterStudentRequest,
    VerifyOTPRequest, ResendOTPRequest, LoginRequest, ForgotPasswordRequest,
    ResetPasswordRequest
)
from backend.app.services.auth_service import auth_service
from backend.app.models.user import User

class AuthController:

    @staticmethod
    def register_student(request: Request, data: RegisterStudentRequest, db: Session):
        ip = request.client.host if request.client else None
        return auth_service.register_student(db, data, ip_address=ip)

    @staticmethod
    def verify_otp(request: Request, data: VerifyOTPRequest, db: Session):
        ip = request.client.host if request.client else None
        return auth_service.verify_registration_otp(db, data, ip_address=ip)

    @staticmethod
    def resend_otp(data: ResendOTPRequest, db: Session):
        return auth_service.resend_otp(db, data.account_identifier)

    @staticmethod
    def login(request: Request, data: LoginRequest, db: Session):
        ip = request.client.host if request.client else None
        ua = request.headers.get("user-agent")
        return auth_service.login(db, data, ip_address=ip, user_agent=ua)

    @staticmethod
    def forgot_password(request: Request, data: ForgotPasswordRequest, db: Session):
        ip = request.client.host if request.client else None
        return auth_service.forgot_password(db, data.email, ip_address=ip)

    @staticmethod
    def reset_password(request: Request, data: ResetPasswordRequest, db: Session):
        ip = request.client.host if request.client else None
        return auth_service.reset_password(db, data, ip_address=ip)

    @staticmethod
    def logout(request: Request, token: str, db: Session):
        ip = request.client.host if request.client else None
        return auth_service.logout(db, token, ip_address=ip)

    @staticmethod
    def get_me(current_user: User, db: Session):
        roles = [ur.role.role_name for ur in current_user.user_roles]
        student_id = current_user.student.id if current_user.student else None
        lecturer_id = current_user.lecturer.id if current_user.lecturer else None
        student = current_user.student
        admin_class = student.administrative_class if student else None
        department = admin_class.department if admin_class else (
            current_user.lecturer.department if current_user.lecturer else None
        )
        return {
            "id": current_user.id,
            "username": current_user.username,
            "email": current_user.email,
            "full_name": current_user.full_name,
            "phone": current_user.phone,
            "avatar_url": current_user.avatar_url,
            "account_status": current_user.account_status.value,
            "roles": roles,
            "student_id": student_id,
            "lecturer_id": lecturer_id,
            "student_code": student.student_code if student else None,
            "lecturer_code": current_user.lecturer.lecturer_code if current_user.lecturer else None,
            "department_name": department.department_name if department else None,
            "administrative_class_name": admin_class.class_name if admin_class else None,
            "created_at": current_user.created_at
        }

    @staticmethod
    def update_profile(request: Request, current_user: User, data: ProfileUpdateRequest, db: Session):
        ip = request.client.host if request.client else None
        return auth_service.update_profile(db, current_user, data, ip_address=ip)

    @staticmethod
    def change_password(
        request: Request,
        current_user: User,
        data: ChangePasswordRequest,
        token: str,
        db: Session,
    ):
        ip = request.client.host if request.client else None
        return auth_service.change_password(
            db, current_user, data, token, ip_address=ip
        )

auth_controller = AuthController()
