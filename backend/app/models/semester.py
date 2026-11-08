from datetime import date
import enum
from sqlalchemy import String, Date, Enum, CheckConstraint, Index, UniqueConstraint
from sqlalchemy.dialects.mysql import BIGINT
from sqlalchemy.orm import Mapped, mapped_column, relationship
from backend.app.core.database import Base

class SemesterStatus(str, enum.Enum):
    PLANNED = "PLANNED"
    ACTIVE = "ACTIVE"
    COMPLETED = "COMPLETED"
    CANCELLED = "CANCELLED"


class Semester(Base):
    __tablename__ = "semesters"

    id: Mapped[int] = mapped_column("semester_id", BIGINT(unsigned=True), key="id", primary_key=True, autoincrement=True)
    semester_code: Mapped[str] = mapped_column(String(32), nullable=False)
    semester_name: Mapped[str] = mapped_column("name", String(100), key="semester_name", nullable=False)
    start_date: Mapped[date] = mapped_column("starts_on", Date, key="start_date", nullable=False)
    end_date: Mapped[date] = mapped_column("ends_on", Date, key="end_date", nullable=False)
    semester_status: Mapped[SemesterStatus] = mapped_column(
        Enum(SemesterStatus), default=SemesterStatus.PLANNED, nullable=False
    )

    __table_args__ = (
        UniqueConstraint("semester_code", name="uq_semesters_code"),
        CheckConstraint("ends_on >= starts_on", name="chk_semesters_dates"),
        Index("idx_semesters_dates", "start_date", "end_date"),
    )

    # Relationships
    class_sections: Mapped[list["ClassSection"]] = relationship("ClassSection", back_populates="semester")
