from pydantic import BaseModel, ConfigDict, EmailStr, Field
from typing import Optional, List
from datetime import date, datetime
from pydantic import model_validator

class LoginRequest(BaseModel):
    username_or_email: str
    password: str

class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user_id: int
    username: str
    full_name: str
    email: str
    roles: List[str]
    student_id: Optional[int] = None
    student_code: Optional[str] = None
    lecturer_id: Optional[int] = None
    lecturer_code: Optional[str] = None

class RegisterStudentRequest(BaseModel):
    student_code: str = Field(..., description="Mã sinh viên do nhà trường cấp")
    full_name: str
    email: EmailStr
    password: str = Field(..., min_length=6)
    phone: Optional[str] = None
    administrative_class_id: int
    department_id: int
    date_of_birth: Optional[date] = None


class AccountIdentifierRequest(BaseModel):
    identifier: Optional[str] = None
    email: Optional[EmailStr] = None
    student_code: Optional[str] = None

    @model_validator(mode="after")
    def require_identifier(self):
        if not (self.identifier or self.email or self.student_code):
            raise ValueError("Cần cung cấp Gmail hoặc mã sinh viên.")
        return self

    @property
    def account_identifier(self) -> str:
        return (self.identifier or self.email or self.student_code or "").strip()


class VerifyOTPRequest(AccountIdentifierRequest):
    otp_code: str = Field(..., pattern=r"^\d{6}$")


class ResendOTPRequest(AccountIdentifierRequest):
    pass

class ForgotPasswordRequest(BaseModel):
    email: EmailStr

class ResetPasswordRequest(BaseModel):
    email: EmailStr
    otp_code: str = Field(..., min_length=6, max_length=6)
    new_password: str = Field(..., min_length=6)

class ChangePasswordRequest(BaseModel):
    old_password: str
    new_password: str = Field(..., min_length=6)

class ProfileUpdateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    phone: Optional[str] = Field(default=None, max_length=32)

    @model_validator(mode="before")
    @classmethod
    def require_contact_field(cls, value):
        if isinstance(value, dict) and "phone" not in value:
            raise ValueError("Cần cung cấp trường số điện thoại.")
        return value

class UserProfileResponse(BaseModel):
    id: int
    username: str
    email: str
    full_name: str
    phone: Optional[str] = None
    avatar_url: Optional[str] = None
    account_status: str
    roles: List[str]
    created_at: datetime
    student_code: Optional[str] = None
    department_name: Optional[str] = None
    administrative_class_name: Optional[str] = None
