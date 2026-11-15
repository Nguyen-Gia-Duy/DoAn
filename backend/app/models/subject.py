from sqlalchemy import String, Boolean, CheckConstraint, Index, SmallInteger, UniqueConstraint
from sqlalchemy.dialects.mysql import BIGINT, TINYINT
from sqlalchemy.orm import Mapped, mapped_column, relationship
from backend.app.core.database import Base

class Subject(Base):
    __tablename__ = "subjects"

    id: Mapped[int] = mapped_column("subject_id", BIGINT(unsigned=True), key="id", primary_key=True, autoincrement=True)
    subject_code: Mapped[str] = mapped_column(String(32), nullable=False)
    subject_name: Mapped[str] = mapped_column("name", String(180), key="subject_name", nullable=False)
    credits: Mapped[int] = mapped_column(
        "credit_count",
        TINYINT(unsigned=True).with_variant(SmallInteger(), "sqlite"),
        key="credits",
        nullable=False,
    )
    description: Mapped[str | None] = mapped_column(String(1000), nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    __table_args__ = (
        UniqueConstraint("subject_code", name="uq_subjects_code"),
        CheckConstraint("credit_count > 0", name="chk_subjects_credits"),
        Index("idx_subjects_name", "subject_name"),
    )

    # Relationships
    departments: Mapped[list["Department"]] = relationship(
        "Department",
        secondary="department_subjects",
        back_populates="subjects",
    )
    class_sections: Mapped[list["ClassSection"]] = relationship("ClassSection", back_populates="subject")
