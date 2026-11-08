from datetime import datetime
import enum

from sqlalchemy import (
    CheckConstraint,
    Enum,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    Numeric,
    UniqueConstraint,
    func,
)
from sqlalchemy.dialects.mysql import BIGINT, DATETIME
from sqlalchemy.orm import Mapped, mapped_column, relationship

from backend.app.core.database import Base
from backend.app.models.attendance_record import (
    AttendanceSource,
    AttendanceStatus,
    RecognitionStatus,
)


class AttendanceRoundType(str, enum.Enum):
    CHECK_IN = "CHECK_IN"
    CHECK_OUT = "CHECK_OUT"


class AttendanceRoundRecord(Base):
    __tablename__ = "attendance_round_records"

    id: Mapped[int] = mapped_column(
        "attendance_round_record_id",
        BIGINT(unsigned=True),
        primary_key=True,
        autoincrement=True,
    )
    attendance_session_id: Mapped[int] = mapped_column(BIGINT(unsigned=True), nullable=False)
    class_section_id: Mapped[int] = mapped_column(BIGINT(unsigned=True), nullable=False)
    student_id: Mapped[int] = mapped_column(BIGINT(unsigned=True), nullable=False)
    round_type: Mapped[AttendanceRoundType] = mapped_column(
        Enum(AttendanceRoundType), nullable=False
    )
    attendance_status: Mapped[AttendanceStatus] = mapped_column(
        Enum(AttendanceStatus), nullable=False
    )
    recognition_status: Mapped[RecognitionStatus] = mapped_column(
        Enum(RecognitionStatus), default=RecognitionStatus.NOT_ATTEMPTED, nullable=False
    )
    attendance_source: Mapped[AttendanceSource] = mapped_column(
        Enum(AttendanceSource), default=AttendanceSource.SYSTEM, nullable=False
    )
    similarity_score: Mapped[float | None] = mapped_column(Numeric(7, 6), nullable=True)
    marked_at: Mapped[datetime | None] = mapped_column(DATETIME(fsp=6), nullable=True)
    updated_by: Mapped[int | None] = mapped_column(
        BIGINT(unsigned=True),
        ForeignKey("users.user_id", ondelete="SET NULL"),
        nullable=True,
    )
    created_at: Mapped[datetime] = mapped_column(
        DATETIME(fsp=6),
        server_default=func.current_timestamp(6),
        nullable=False,
    )
    updated_at: Mapped[datetime] = mapped_column(
        DATETIME(fsp=6),
        server_default=func.current_timestamp(6),
        onupdate=func.current_timestamp(6),
        nullable=False,
    )

    __table_args__ = (
        UniqueConstraint(
            "attendance_session_id",
            "student_id",
            "round_type",
            name="uq_attendance_round_session_student_type",
        ),
        ForeignKeyConstraint(
            ["attendance_session_id", "class_section_id"],
            ["attendance_sessions.id", "attendance_sessions.class_section_id"],
            ondelete="RESTRICT",
            name="fk_attendance_round_session_section",
        ),
        ForeignKeyConstraint(
            ["student_id", "class_section_id"],
            ["enrollments.student_id", "enrollments.class_section_id"],
            ondelete="RESTRICT",
            name="fk_attendance_round_enrollment",
        ),
        CheckConstraint(
            "similarity_score IS NULL OR (similarity_score >= 0 AND similarity_score <= 1)",
            name="chk_attendance_round_similarity",
        ),
        Index(
            "idx_attendance_round_session_type_status",
            "attendance_session_id",
            "round_type",
            "attendance_status",
        ),
        Index(
            "idx_attendance_round_student_time",
            "student_id",
            "marked_at",
        ),
    )

    attendance_session: Mapped["AttendanceSession"] = relationship(
        "AttendanceSession", back_populates="round_records"
    )
