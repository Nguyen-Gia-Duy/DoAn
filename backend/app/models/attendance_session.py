from datetime import datetime, date
import enum
from sqlalchemy import Date, Enum, ForeignKey, ForeignKeyConstraint, UniqueConstraint, CheckConstraint, Index, String, func
from sqlalchemy.dialects.mysql import BIGINT, DATETIME, SMALLINT
from sqlalchemy.orm import Mapped, mapped_column, relationship
from backend.app.core.database import Base

class SessionStatus(str, enum.Enum):
    SCHEDULED = "SCHEDULED"
    OPEN = "OPEN"
    CLOSED = "CLOSED"
    CANCELLED = "CANCELLED"

class AttendanceSession(Base):
    __tablename__ = "attendance_sessions"

    id: Mapped[int] = mapped_column("attendance_session_id", BIGINT(unsigned=True), key="id", primary_key=True, autoincrement=True)
    class_section_id: Mapped[int] = mapped_column(
        BIGINT(unsigned=True), 
        ForeignKey("class_sections.id", ondelete="RESTRICT"),
        nullable=False
    )
    session_code: Mapped[str] = mapped_column(String(9), nullable=False)
    schedule_id: Mapped[int | None] = mapped_column(BIGINT(unsigned=True), nullable=True)
    session_date: Mapped[date] = mapped_column(Date, nullable=False)
    scheduled_start_at: Mapped[datetime] = mapped_column(DATETIME(fsp=6), nullable=False)
    scheduled_end_at: Mapped[datetime] = mapped_column(DATETIME(fsp=6), nullable=False)
    opened_at: Mapped[datetime | None] = mapped_column(DATETIME(fsp=6), nullable=True)
    closed_at: Mapped[datetime | None] = mapped_column(DATETIME(fsp=6), nullable=True)
    late_after_minutes: Mapped[int] = mapped_column(SMALLINT(unsigned=True), default=0, nullable=False)
    session_status: Mapped[SessionStatus] = mapped_column(
        Enum(SessionStatus), default=SessionStatus.SCHEDULED, nullable=False
    )
    created_by: Mapped[int] = mapped_column(
        BIGINT(unsigned=True), ForeignKey("users.user_id", ondelete="RESTRICT"), nullable=False
    )
    created_at: Mapped[datetime] = mapped_column(
        DATETIME(fsp=6), 
        default=func.current_timestamp(6), 
        nullable=False
    )

    __table_args__ = (
        ForeignKeyConstraint(
            ["schedule_id", "class_section_id"],
            ["schedules.id", "schedules.class_section_id"],
            ondelete="RESTRICT",
            name="fk_attendance_sessions_schedule_section",
        ),
        UniqueConstraint("id", "class_section_id", name="uq_attendance_sessions_id_section"),
        UniqueConstraint("session_code", name="uq_attendance_sessions_session_code"),
        UniqueConstraint("schedule_id", "session_date", name="uq_attendance_sessions_schedule_date"),
        CheckConstraint("scheduled_end_at > scheduled_start_at", name="chk_attendance_sessions_scheduled_times"),
        CheckConstraint("closed_at IS NULL OR opened_at IS NULL OR closed_at >= opened_at", name="chk_attendance_sessions_actual_times"),
        Index("idx_attendance_sessions_creator", "created_by", "created_at"),
        Index("idx_attendance_sessions_section_date", "class_section_id", "session_date"),
    )

    class_section: Mapped["ClassSection"] = relationship("ClassSection", back_populates="attendance_sessions")
    schedule: Mapped["Schedule | None"] = relationship("Schedule", viewonly=True)
    attendance_records: Mapped[list["AttendanceRecord"]] = relationship("AttendanceRecord", back_populates="attendance_session", cascade="all, delete-orphan")
    round_records: Mapped[list["AttendanceRoundRecord"]] = relationship(
        "AttendanceRoundRecord", back_populates="attendance_session"
    )
    recognition_attempts: Mapped[list["RecognitionAttempt"]] = relationship("RecognitionAttempt", back_populates="attendance_session", cascade="all, delete-orphan")
