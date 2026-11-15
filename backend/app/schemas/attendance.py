from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, Field, model_validator


class FaceRegisterRequest(BaseModel):
    challenge_id: str = Field(..., min_length=36, max_length=36)
    challenge_frames: list[str] = Field(..., min_length=3, max_length=3)
    consent_biometric: bool
    @model_validator(mode="after")
    def validate_frame_sizes(self):
        if any(len(frame) > 7_500_000 for frame in self.challenge_frames):
            raise ValueError("Mỗi ảnh challenge không được vượt quá 5MB.")
        return self


class FaceProfileUpdateRequest(FaceRegisterRequest):
    current_password: str = Field(..., min_length=1, max_length=128)


class FaceChallengeRequest(BaseModel):
    purpose: Literal["REGISTRATION", "UPDATE"] = "REGISTRATION"
    session_code: str | None = Field(
        default=None,
        min_length=9,
        max_length=9,
        pattern=r"^DD-[A-HJ-NP-Z2-9]{6}$",
    )


class FaceProfileRejectRequest(BaseModel):
    reason: str = Field(..., min_length=10, max_length=500)


class VerifyPoseRequest(BaseModel):
    image_base64: str = Field(..., max_length=7_500_000, description="Dữ liệu ảnh base64 tối đa 5MB")


class AttendanceSessionCreate(BaseModel):
    class_section_id: int
    schedule_id: int | None = None
    session_date: date
    scheduled_start_at: datetime | None = None
    scheduled_end_at: datetime | None = None
    late_after_minutes: int = Field(default=0, ge=0, le=65535)

    @model_validator(mode="after")
    def require_schedule_or_times(self):
        if self.schedule_id is None and (
            self.scheduled_start_at is None or self.scheduled_end_at is None
        ):
            raise ValueError("Provide a schedule or both scheduled start and end times.")
        return self


class FaceCheckInRequest(BaseModel):
    session_id: int | None = Field(default=None, gt=0)
    session_code: str | None = Field(
        default=None,
        min_length=9,
        max_length=9,
        pattern=r"^DD-[A-HJ-NP-Z2-9]{6}$",
    )
    challenge_id: str = Field(..., min_length=36, max_length=36)
    challenge_frames: list[str] = Field(..., min_length=3, max_length=3)
    device_info: str | None = Field(default="Web Camera", max_length=255)

    @model_validator(mode="after")
    def validate_challenge_frame_sizes(self):
        if any(len(frame) > 7_500_000 for frame in self.challenge_frames):
            raise ValueError("Mỗi ảnh challenge không được vượt quá 5MB.")
        return self

    @model_validator(mode="after")
    def require_one_session_identifier(self):
        if (self.session_id is None) == (self.session_code is None):
            raise ValueError("Provide exactly one of session_id or session_code.")
        return self


class AttendanceAdjustmentCreate(BaseModel):
    attendance_record_id: int
    new_status: Literal["PRESENT", "LATE", "ABSENT", "EXCUSED", "NEEDS_REVIEW"]
    reason: str = Field(..., min_length=1, max_length=500)
    round_type: Literal["CHECK_IN", "CHECK_OUT"] | None = None
