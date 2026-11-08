import enum
from datetime import datetime
from sqlalchemy import String, Enum, ForeignKey, CheckConstraint, Index, UniqueConstraint, func
from sqlalchemy.dialects.mysql import BIGINT, DATETIME, SMALLINT
from sqlalchemy.orm import Mapped, mapped_column, relationship
from backend.app.core.database import Base

class SectionStatus(str, enum.Enum):
    PLANNED = "PLANNED"
    OPEN = "OPEN"
    IN_PROGRESS = "IN_PROGRESS"
    COMPLETED = "COMPLETED"
    CANCELLED = "CANCELLED"

class ClassSection(Base):
    __tablename__ = "class_sections"

    id: Mapped[int] = mapped_column("class_section_id", BIGINT(unsigned=True), key="id", primary_key=True, autoincrement=True)
    section_code: Mapped[str] = mapped_column(String(32), nullable=False)
    subject_id: Mapped[int] = mapped_column(
        BIGINT(unsigned=True), 
        ForeignKey("subjects.id", ondelete="RESTRICT"), 
        nullable=False
    )
    semester_id: Mapped[int] = mapped_column(
        BIGINT(unsigned=True), 
        ForeignKey("semesters.id", ondelete="RESTRICT"), 
        nullable=False
    )
    lecturer_id: Mapped[int] = mapped_column(
        BIGINT(unsigned=True), 
        ForeignKey("lecturers.id", ondelete="RESTRICT"), 
        nullable=False
    )
    max_capacity: Mapped[int | None] = mapped_column("capacity", SMALLINT(unsigned=True), key="max_capacity", nullable=True)
    status: Mapped[SectionStatus] = mapped_column("section_status", Enum(SectionStatus), key="status", default=SectionStatus.PLANNED, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DATETIME(fsp=6), 
        default=func.current_timestamp(6), 
        nullable=False
    )
    __table_args__ = (
        UniqueConstraint("semester_id", "section_code", name="uq_class_sections_semester_code"),
        UniqueConstraint("id", "section_code", name="uq_class_sections_id_section"),
        CheckConstraint("capacity IS NULL OR capacity > 0", name="chk_class_sections_capacity"),
        Index("idx_class_sections_lecturer_semester", "lecturer_id", "semester_id"),
        Index("idx_class_sections_subject_semester", "subject_id", "semester_id"),
    )

    # Relationships
    subject: Mapped["Subject"] = relationship("Subject", back_populates="class_sections")
    semester: Mapped["Semester"] = relationship("Semester", back_populates="class_sections")
    lecturer: Mapped["Lecturer"] = relationship("Lecturer", back_populates="class_sections")
    enrollments: Mapped[list["Enrollment"]] = relationship("Enrollment", back_populates="class_section", cascade="all, delete-orphan")
    schedules: Mapped[list["Schedule"]] = relationship("Schedule", back_populates="class_section", cascade="all, delete-orphan")
    attendance_sessions: Mapped[list["AttendanceSession"]] = relationship("AttendanceSession", back_populates="class_section", cascade="all, delete-orphan")
