from typing import Literal

from pydantic import BaseModel, Field


class AttendanceReviewCreate(BaseModel):
    attendance_record_id: int = Field(gt=0)
    round_type: Literal["CHECK_IN", "CHECK_OUT"] | None = None
    reason: str = Field(min_length=10, max_length=1000)


class AttendanceReviewDecision(BaseModel):
    request_status: Literal["ACCEPTED", "REJECTED"]
    response: str = Field(min_length=1, max_length=1000)
    new_status: Literal["PRESENT", "LATE", "ABSENT", "EXCUSED", "NEEDS_REVIEW"] | None = None
