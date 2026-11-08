from datetime import datetime, date
import enum
from sqlalchemy import String, Date, Enum, ForeignKey, Index, UniqueConstraint, func
from sqlalchemy.dialects.mysql import BIGINT, DATETIME
from sqlalchemy.orm import Mapped, mapped_column, relationship
from backend.app.core.database import Base

class StudentStatus(str, enum.Enum):
    ACTIVE = "ACTIVE"
    SUSPENDED = "SUSPENDED"
    GRADUATED = "GRADUATED"
    WITHDRAWN = "WITHDRAWN"


AcademicStatus = StudentStatus

class Student(Base):
    __tablename__ = "students"
    __table_args__ = (
        UniqueConstraint("user_id", name="uq_students_user"),
        UniqueConstraint("student_code", name="uq_students_code"),
        Index("idx_students_admin_class_status", "administrative_class_id", "student_status"),
    )

    id: Mapped[int] = mapped_column("student_id", BIGINT(unsigned=True), key="id", primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(
        BIGINT(unsigned=True),
        ForeignKey("users.user_id", ondelete="RESTRICT"),
        nullable=False
    )
    student_code: Mapped[str] = mapped_column(String(32), nullable=False)
    administrative_class_id: Mapped[int] = mapped_column(
        BIGINT(unsigned=True), 
        ForeignKey("administrative_classes.id", ondelete="RESTRICT"),
        nullable=False
    )
    date_of_birth: Mapped[date | None] = mapped_column(Date, nullable=True)
    student_status: Mapped[StudentStatus] = mapped_column(
        "student_status",
        Enum(StudentStatus),
        default=StudentStatus.ACTIVE,
        nullable=False
    )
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

    # Relationships
    user: Mapped["User"] = relationship("User", back_populates="student")
    administrative_class: Mapped["AdministrativeClass"] = relationship("AdministrativeClass", back_populates="students")
    enrollments: Mapped[list["Enrollment"]] = relationship("Enrollment", back_populates="student", cascade="all, delete-orphan")
    face_profile: Mapped["FaceProfile | None"] = relationship("FaceProfile", back_populates="student", uselist=False, cascade="all, delete-orphan")
