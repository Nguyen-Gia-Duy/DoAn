from datetime import datetime
import enum
from sqlalchemy import String, Enum, ForeignKeyConstraint, CheckConstraint, Index, Numeric, func
from sqlalchemy.dialects.mysql import BIGINT, DATETIME
from sqlalchemy.orm import Mapped, mapped_column, relationship
from backend.app.core.database import Base

class RecognitionOutcome(str, enum.Enum):
    MATCHED = "MATCHED"
    NO_MATCH = "NO_MATCH"
    QUALITY_REJECTED = "QUALITY_REJECTED"
    ERROR = "ERROR"

class RecognitionAttempt(Base):
    __tablename__ = "recognition_attempts"

    id: Mapped[int] = mapped_column("recognition_attempt_id", BIGINT(unsigned=True), key="id", primary_key=True, autoincrement=True)
    attendance_session_id: Mapped[int] = mapped_column(
        BIGINT(unsigned=True), nullable=False
    )
    class_section_id: Mapped[int] = mapped_column(BIGINT(unsigned=True), nullable=False)
    student_id: Mapped[int] = mapped_column(BIGINT(unsigned=True), nullable=False)
    outcome: Mapped[RecognitionOutcome] = mapped_column(Enum(RecognitionOutcome), nullable=False)
    similarity_score: Mapped[float | None] = mapped_column(Numeric(7, 6), nullable=True)
    model_name: Mapped[str] = mapped_column(String(100), nullable=False)
    model_version: Mapped[str] = mapped_column(String(64), nullable=False)
    attempted_at: Mapped[datetime] = mapped_column(DATETIME(fsp=6), default=func.current_timestamp(6), nullable=False)

    __table_args__ = (
        ForeignKeyConstraint(
            ["attendance_session_id", "class_section_id"],
            ["attendance_sessions.id", "attendance_sessions.class_section_id"],
            ondelete="RESTRICT",
            name="fk_recognition_attempts_session_section",
        ),
        ForeignKeyConstraint(
            ["student_id", "class_section_id"],
            ["enrollments.student_id", "enrollments.class_section_id"],
            ondelete="RESTRICT",
            name="fk_recognition_attempts_enrollment",
        ),
        CheckConstraint(
            "similarity_score IS NULL OR (similarity_score >= 0 AND similarity_score <= 1)",
            name="chk_recognition_attempts_similarity",
        ),
        Index("idx_recognition_attempts_section_student", "class_section_id", "student_id"),
        Index("idx_recognition_attempts_session_student_time", "attendance_session_id", "student_id", "attempted_at"),
    )

    # Relationships
    attendance_session: Mapped["AttendanceSession"] = relationship("AttendanceSession", back_populates="recognition_attempts")
