from sqlalchemy import String, ForeignKey, Boolean, Integer, Index, UniqueConstraint
from sqlalchemy.dialects.mysql import BIGINT, YEAR
from sqlalchemy.orm import Mapped, mapped_column, relationship
from backend.app.core.database import Base

class AdministrativeClass(Base):
    __tablename__ = "administrative_classes"

    id: Mapped[int] = mapped_column("administrative_class_id", BIGINT(unsigned=True), key="id", primary_key=True, autoincrement=True)
    class_code: Mapped[str] = mapped_column(String(32), nullable=False)
    class_name: Mapped[str] = mapped_column("name", String(120), key="class_name", nullable=False)
    department_id: Mapped[int] = mapped_column(
        BIGINT(unsigned=True), 
        ForeignKey("departments.id", ondelete="RESTRICT"),
        nullable=False
    )
    admission_year: Mapped[int | None] = mapped_column(
        YEAR().with_variant(Integer(), "sqlite"),
        nullable=True,
    )
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    __table_args__ = (
        UniqueConstraint("department_id", "class_code", name="uq_admin_classes_department_code"),
        Index("idx_admin_classes_department", "department_id"),
    )

    # Relationships
    department: Mapped["Department"] = relationship("Department", back_populates="administrative_classes")
    students: Mapped[list["Student"]] = relationship("Student", back_populates="administrative_class")
