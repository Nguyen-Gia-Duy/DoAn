from datetime import datetime
import enum
from sqlalchemy import Enum, ForeignKey, Index, UniqueConstraint, func
from sqlalchemy.dialects.mysql import BIGINT, DATETIME
from sqlalchemy.orm import Mapped, mapped_column, relationship
from backend.app.core.database import Base

class EnrollmentStatus(str, enum.Enum):
    REGISTERED = "REGISTERED"
    WITHDRAWN = "WITHDRAWN"
    COMPLETED = "COMPLETED"

class Enrollment(Base):
    __tablename__ = "enrollments"

    id: Mapped[int] = mapped_column("enrollment_id", BIGINT(unsigned=True), key="id", primary_key=True, autoincrement=True)
    student_id: Mapped[int] = mapped_column(
        BIGINT(unsigned=True), 
        ForeignKey("students.id", ondelete="RESTRICT"),
        nullable=False
    )
    class_section_id: Mapped[int] = mapped_column(
        BIGINT(unsigned=True), 
        ForeignKey("class_sections.id", ondelete="RESTRICT"),
        nullable=False
    )
    enrollment_status: Mapped[EnrollmentStatus] = mapped_column(
        Enum(EnrollmentStatus), 
        default=EnrollmentStatus.REGISTERED,
        nullable=False
    )
    enrolled_at: Mapped[datetime] = mapped_column(
        DATETIME(fsp=6), 
        default=func.current_timestamp(6), 
        nullable=False
    )
    status_changed_at: Mapped[datetime | None] = mapped_column(DATETIME(fsp=6), nullable=True)
    created_by: Mapped[int | None] = mapped_column(
        BIGINT(unsigned=True), ForeignKey("users.user_id", ondelete="SET NULL"), nullable=True
    )

    __table_args__ = (
        UniqueConstraint("student_id", "class_section_id", name="uq_enrollments_student_section"),
        Index("idx_enrollments_section_status", "class_section_id", "enrollment_status"),
        Index("idx_enrollments_section_student", "class_section_id", "student_id"),
        Index("idx_enrollments_student_status", "student_id", "enrollment_status"),
    )

    # Relationships
    student: Mapped["Student"] = relationship("Student", back_populates="enrollments")
    class_section: Mapped["ClassSection"] = relationship("ClassSection", back_populates="enrollments")
