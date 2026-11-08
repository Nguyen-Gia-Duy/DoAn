from datetime import datetime
import enum
from sqlalchemy import String, Enum, ForeignKey, Index, UniqueConstraint, func
from sqlalchemy.dialects.mysql import BIGINT, DATETIME
from sqlalchemy.orm import Mapped, mapped_column, relationship
from backend.app.core.database import Base

class LecturerStatus(str, enum.Enum):
    ACTIVE = "ACTIVE"
    INACTIVE = "INACTIVE"

class Lecturer(Base):
    __tablename__ = "lecturers"
    __table_args__ = (
        UniqueConstraint("user_id", name="uq_lecturers_user"),
        UniqueConstraint("staff_code", name="uq_lecturers_staff_code"),
        Index("idx_lecturers_department_status", "department_id", "lecturer_status"),
    )

    id: Mapped[int] = mapped_column("lecturer_id", BIGINT(unsigned=True), key="id", primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(
        BIGINT(unsigned=True),
        ForeignKey("users.user_id", ondelete="RESTRICT"),
        nullable=False
    )
    lecturer_code: Mapped[str] = mapped_column("staff_code", String(32), nullable=False)
    department_id: Mapped[int] = mapped_column(
        BIGINT(unsigned=True), 
        ForeignKey("departments.id", ondelete="RESTRICT"),
        nullable=False
    )
    status: Mapped[LecturerStatus] = mapped_column("lecturer_status", Enum(LecturerStatus), default=LecturerStatus.ACTIVE, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DATETIME(fsp=6), 
        default=func.current_timestamp(6), 
        nullable=False
    )
    # Relationships
    user: Mapped["User"] = relationship("User", back_populates="lecturer")
    department: Mapped["Department"] = relationship("Department", back_populates="lecturers")
    class_sections: Mapped[list["ClassSection"]] = relationship("ClassSection", back_populates="lecturer")
