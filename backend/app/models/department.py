from datetime import datetime
from sqlalchemy import String, Boolean, Index, UniqueConstraint, func
from sqlalchemy.dialects.mysql import BIGINT, DATETIME
from sqlalchemy.orm import Mapped, mapped_column, relationship
from backend.app.core.database import Base

class Department(Base):
    __tablename__ = "departments"

    id: Mapped[int] = mapped_column("department_id", BIGINT(unsigned=True), key="id", primary_key=True, autoincrement=True)
    department_code: Mapped[str] = mapped_column(String(32), nullable=False)
    department_name: Mapped[str] = mapped_column("name", String(160), key="department_name", nullable=False)
    description: Mapped[str | None] = mapped_column(String(500), nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DATETIME(fsp=6), 
        default=func.current_timestamp(6), 
        nullable=False
    )

    __table_args__ = (
        UniqueConstraint("department_code", name="uq_departments_code"),
        Index("idx_departments_active_name", "is_active", "department_name"),
    )

    # Relationships
    administrative_classes: Mapped[list["AdministrativeClass"]] = relationship("AdministrativeClass", back_populates="department")
    lecturers: Mapped[list["Lecturer"]] = relationship("Lecturer", back_populates="department")
    subjects: Mapped[list["Subject"]] = relationship(
        "Subject",
        secondary="department_subjects",
        back_populates="departments",
    )
