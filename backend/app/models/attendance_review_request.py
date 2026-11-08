import enum
from datetime import datetime

from sqlalchemy import (
    CheckConstraint,
    Enum,
    ForeignKey,
    Index,
    String,
    UniqueConstraint,
    func,
)
from sqlalchemy.dialects.mysql import BIGINT, DATETIME
from sqlalchemy.orm import Mapped, mapped_column, relationship

from backend.app.core.database import Base
from backend.app.models.attendance_round_record import AttendanceRoundType
from backend.app.models.attendance_record import AttendanceStatus
from backend.app.models.attendance_record import AttendanceRecord
from backend.app.models.student import Student
from backend.app.models.user import User


class AttendanceReviewStatus(str, enum.Enum):
    PENDING = "PENDING"
    ACCEPTED = "ACCEPTED"
    REJECTED = "REJECTED"


class AttendanceReviewRequest(Base):
    __tablename__ = "attendance_review_requests"

    id: Mapped[int] = mapped_column(
        "attendance_review_request_id",
        BIGINT(unsigned=True),
        primary_key=True,
        autoincrement=True,
    )
    attendance_record_id: Mapped[int] = mapped_column(
        BIGINT(unsigned=True),
        ForeignKey("attendance_records.id", ondelete="RESTRICT"),
        nullable=False,
    )
    student_id: Mapped[int] = mapped_column(
        BIGINT(unsigned=True),
        ForeignKey("students.id", ondelete="RESTRICT"),
        nullable=False,
    )
    round_type: Mapped[AttendanceRoundType | None] = mapped_column(
        Enum(AttendanceRoundType),
        nullable=True,
    )
    reason: Mapped[str] = mapped_column(String(1000), nullable=False)
    request_status: Mapped[AttendanceReviewStatus] = mapped_column(
        Enum(AttendanceReviewStatus),
        default=AttendanceReviewStatus.PENDING,
        nullable=False,
    )
    pending_key: Mapped[str | None] = mapped_column(String(64), nullable=True)
    response: Mapped[str | None] = mapped_column(String(1000), nullable=True)
    reviewed_by: Mapped[int | None] = mapped_column(
        BIGINT(unsigned=True),
        ForeignKey("users.user_id", ondelete="RESTRICT"),
        nullable=True,
    )
    reviewed_at: Mapped[datetime | None] = mapped_column(
        DATETIME(fsp=6),
        nullable=True,
    )
    before_status: Mapped[AttendanceStatus | None] = mapped_column(
        Enum(AttendanceStatus),
        nullable=True,
    )
    after_status: Mapped[AttendanceStatus | None] = mapped_column(
        Enum(AttendanceStatus),
        nullable=True,
    )
    created_at: Mapped[datetime] = mapped_column(
        DATETIME(fsp=6),
        server_default=func.current_timestamp(6),
        nullable=False,
    )

    __table_args__ = (
        UniqueConstraint("pending_key", name="uq_attendance_review_pending_key"),
        CheckConstraint(
            "(request_status = 'PENDING' AND pending_key IS NOT NULL) OR "
            "(request_status <> 'PENDING' AND pending_key IS NULL)",
            name="chk_attendance_review_pending_key",
        ),
        CheckConstraint(
            "(reviewed_at IS NULL AND reviewed_by IS NULL) OR "
            "(reviewed_at IS NOT NULL AND reviewed_by IS NOT NULL)",
            name="chk_attendance_review_decision_actor",
        ),
        Index("idx_attendance_review_student_time", "student_id", "created_at"),
        Index("idx_attendance_review_status_time", "request_status", "created_at"),
    )

    attendance_record: Mapped["AttendanceRecord"] = relationship()
    student: Mapped["Student"] = relationship()
    reviewer: Mapped["User | None"] = relationship()
