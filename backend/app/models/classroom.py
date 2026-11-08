from sqlalchemy import String, Boolean, CheckConstraint, Index, UniqueConstraint
from sqlalchemy.dialects.mysql import BIGINT, SMALLINT
from sqlalchemy.orm import Mapped, mapped_column, relationship
from backend.app.core.database import Base

class Classroom(Base):
    __tablename__ = "classrooms"

    id: Mapped[int] = mapped_column("classroom_id", BIGINT(unsigned=True), key="id", primary_key=True, autoincrement=True)
    campus_code: Mapped[str] = mapped_column(String(32), nullable=False)
    building_code: Mapped[str] = mapped_column(String(32), nullable=False)
    room_code: Mapped[str] = mapped_column(String(32), nullable=False)
    capacity: Mapped[int] = mapped_column(SMALLINT(unsigned=True), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    __table_args__ = (
        UniqueConstraint("campus_code", "building_code", "room_code", name="uq_classrooms_location"),
        CheckConstraint("capacity > 0", name="chk_classrooms_capacity"),
        Index("idx_classrooms_active", "is_active"),
    )

    # Relationships
    schedules: Mapped[list["Schedule"]] = relationship("Schedule", back_populates="classroom")
