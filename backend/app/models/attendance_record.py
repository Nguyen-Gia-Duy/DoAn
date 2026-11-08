from datetime import datetime
import enum
from sqlalchemy import String, Enum, ForeignKey, ForeignKeyConstraint, UniqueConstraint, CheckConstraint, Index, Numeric, func
from sqlalchemy.dialects.mysql import BIGINT, DATETIME
from sqlalchemy.orm import Mapped, mapped_column, relationship
from backend.app.core.database import Base

class AttendanceStatus(str, enum.Enum):
    PRESENT = "PRESENT"
    LATE = "LATE"
    ABSENT = "ABSENT"
    EXCUSED = "EXCUSED"
    NEEDS_REVIEW = "NEEDS_REVIEW"

class RecognitionStatus(str, enum.Enum):
    NOT_ATTEMPTED = "NOT_ATTEMPTED"
    MATCHED = "MATCHED"
    NO_MATCH = "NO_MATCH"
    MANUAL = "MANUAL"


class AttendanceSource(str, enum.Enum):
    FACE = "FACE"
    MANUAL = "MANUAL"
    SYSTEM = "SYSTEM"

class AttendanceRecord(Base):
    __tablename__ = "attendance_records"

    id: Mapped[int] = mapped_column("attendance_record_id", BIGINT(unsigned=True), key="id", primary_key=True, autoincrement=True)
    attendance_session_id: Mapped[int] = mapped_column(
        BIGINT(unsigned=True),
        nullable=False
    )
    class_section_id: Mapped[int] = mapped_column(BIGINT(unsigned=True), nullable=False)
    student_id: Mapped[int] = mapped_column(BIGINT(unsigned=True), nullable=False)
    attendance_status: Mapped[AttendanceStatus] = mapped_column(
        Enum(AttendanceStatus), 
        default=AttendanceStatus.ABSENT, 
        nullable=False,
    )
    recognition_status: Mapped[RecognitionStatus] = mapped_column(
        Enum(RecognitionStatus), default=RecognitionStatus.NOT_ATTEMPTED, nullable=False
    )
    similarity_score: Mapped[float | None] = mapped_column(Numeric(7, 6), nullable=True)
    attendance_source: Mapped[AttendanceSource] = mapped_column(
        Enum(AttendanceSource), default=AttendanceSource.SYSTEM, nullable=False
    )
    marked_at: Mapped[datetime | None] = mapped_column(DATETIME(fsp=6), nullable=True)
    updated_by: Mapped[int | None] = mapped_column(
        BIGINT(unsigned=True), ForeignKey("users.user_id", ondelete="SET NULL"), nullable=True
    )
    note: Mapped[str | None] = mapped_column(String(500), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DATETIME(fsp=6), 
        default=func.current_timestamp(6), 
        nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DATETIME(fsp=6), 
        default=func.current_timestamp(6), 
        onupdate=func.current_timestamp(6), 
        nullable=False
    )

    __table_args__ = (
        UniqueConstraint("attendance_session_id", "student_id", name="uq_attendance_records_session_student"),
        ForeignKeyConstraint(
            ["attendance_session_id", "class_section_id"],
            ["attendance_sessions.id", "attendance_sessions.class_section_id"],
            ondelete="RESTRICT",
            name="fk_attendance_records_session_section",
        ),
        ForeignKeyConstraint(
            ["student_id", "class_section_id"],
            ["enrollments.student_id", "enrollments.class_section_id"],
            ondelete="RESTRICT",
            name="fk_attendance_records_enrollment",
        ),
        CheckConstraint(
            "similarity_score IS NULL OR (similarity_score >= 0 AND similarity_score <= 1)",
            name="chk_attendance_records_similarity",
        ),
        Index("idx_attendance_records_section_student", "class_section_id", "student_id"),
        Index("idx_attendance_records_session_status", "attendance_session_id", "attendance_status"),
        Index("idx_attendance_records_student_time", "student_id", "marked_at"),
    )

    # Relationships
    attendance_session: Mapped["AttendanceSession"] = relationship("AttendanceSession", back_populates="attendance_records")
    adjustments: Mapped[list["AttendanceAdjustment"]] = relationship("AttendanceAdjustment", back_populates="attendance_record", cascade="all, delete-orphan")
