from fastapi import APIRouter, Depends, Request
from sqlalchemy.orm import Session
from backend.app.core.database import get_db
from backend.app.core.dependencies import get_current_user, require_roles, oauth2_scheme
from backend.app.controllers.auth_controller import auth_controller
from backend.app.schemas.auth import (
    RegisterStudentRequest, VerifyOTPRequest, ResendOTPRequest,
    LoginRequest, ForgotPasswordRequest, ResetPasswordRequest,
    ChangePasswordRequest, ProfileUpdateRequest,
)
from backend.app.models.user import User

router = APIRouter(prefix="/auth", tags=["Xác thực & Tài khoản"])

@router.post("/register-student", summary="Admin tạo tài khoản sinh viên và gửi OTP qua Gmail")
def register_student(
    request: Request,
    data: RegisterStudentRequest,
    current_user: User = Depends(require_roles(["ADMIN"])),
    db: Session = Depends(get_db),
):
    return auth_controller.register_student(request, data, db)

@router.post("/verify-otp", summary="Xác thực OTP kích hoạt tài khoản")
def verify_otp(request: Request, data: VerifyOTPRequest, db: Session = Depends(get_db)):
    return auth_controller.verify_otp(request, data, db)

@router.post("/resend-otp", summary="Gửi lại mã xác thực OTP qua Gmail")
def resend_otp(data: ResendOTPRequest, db: Session = Depends(get_db)):
    return auth_controller.resend_otp(data, db)

@router.post("/login", summary="Đăng nhập tài khoản bằng JWT Token")
def login(request: Request, data: LoginRequest, db: Session = Depends(get_db)):
    return auth_controller.login(request, data, db)

@router.post("/forgot-password", summary="Yêu cầu OTP đặt lại mật khẩu")
def forgot_password(request: Request, data: ForgotPasswordRequest, db: Session = Depends(get_db)):
    return auth_controller.forgot_password(request, data, db)

@router.post("/reset-password", summary="Đặt lại mật khẩu mới bằng OTP")
def reset_password(request: Request, data: ResetPasswordRequest, db: Session = Depends(get_db)):
    return auth_controller.reset_password(request, data, db)

@router.post("/logout", summary="Đăng xuất và thu hồi phiên làm việc")
def logout(request: Request, token: str = Depends(oauth2_scheme), db: Session = Depends(get_db)):
    return auth_controller.logout(request, token, db)

@router.get("/me", summary="Lấy thông tin tài khoản đang đăng nhập")
def get_me(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return auth_controller.get_me(current_user, db)

@router.patch("/me/profile", summary="Cập nhật thông tin liên hệ cá nhân")
def update_my_profile(
    request: Request,
    data: ProfileUpdateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return auth_controller.update_profile(request, current_user, data, db)

@router.post("/change-password", summary="Đổi mật khẩu sau khi xác minh mật khẩu hiện tại")
def change_password(
    request: Request,
    data: ChangePasswordRequest,
    current_user: User = Depends(get_current_user),
    token: str = Depends(oauth2_scheme),
    db: Session = Depends(get_db),
):
    return auth_controller.change_password(request, current_user, data, token, db)
