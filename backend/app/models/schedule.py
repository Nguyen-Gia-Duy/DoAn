from datetime import datetime, time, date
import enum
from sqlalchemy import Time, Date, Enum, ForeignKey, ForeignKeyConstraint, CheckConstraint, Index, SmallInteger, UniqueConstraint, func
from sqlalchemy.dialects.mysql import BIGINT, DATETIME, TINYINT
from sqlalchemy.orm import Mapped, mapped_column, relationship
from backend.app.core.database import Base

class ScheduleStatus(str, enum.Enum):
    ACTIVE = "ACTIVE"
    SUSPENDED = "SUSPENDED"
    CANCELLED = "CANCELLED"

class Schedule(Base):
    __tablename__ = "schedules"

    __table_args__ = (
        UniqueConstraint("id", "class_section_id", name="uq_schedules_id_section"),
        CheckConstraint("weekday BETWEEN 1 AND 7", name="chk_schedules_weekday"),
        CheckConstraint("ends_at > starts_at", name="chk_schedules_times"),
        CheckConstraint("effective_until IS NULL OR effective_until >= effective_from", name="chk_schedules_effective_dates"),
        Index("idx_schedules_room_weekday", "classroom_id", "weekday", "starts_at", "ends_at"),
        Index("idx_schedules_section_dates", "class_section_id", "effective_from", "effective_until"),
    )

    id: Mapped[int] = mapped_column("schedule_id", BIGINT(unsigned=True), key="id", primary_key=True, autoincrement=True)
    class_section_id: Mapped[int] = mapped_column(
        BIGINT(unsigned=True), 
        ForeignKey("class_sections.id", ondelete="RESTRICT"),
        nullable=False
    )
    classroom_id: Mapped[int] = mapped_column(
        BIGINT(unsigned=True), 
        ForeignKey("classrooms.id", ondelete="RESTRICT"),
        nullable=False
    )
    weekday: Mapped[int] = mapped_column(
        TINYINT(unsigned=True).with_variant(SmallInteger(), "sqlite"),
        nullable=False,
    )
    starts_at: Mapped[time] = mapped_column(Time, nullable=False)
    ends_at: Mapped[time] = mapped_column(Time, nullable=False)
    effective_from: Mapped[date] = mapped_column(Date, nullable=False)
    effective_until: Mapped[date | None] = mapped_column(Date, nullable=True)
    schedule_status: Mapped[ScheduleStatus] = mapped_column(
        Enum(ScheduleStatus), default=ScheduleStatus.ACTIVE, nullable=False
    )
    created_by: Mapped[int | None] = mapped_column(
        BIGINT(unsigned=True), ForeignKey("users.user_id", ondelete="SET NULL"), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DATETIME(fsp=6), 
        default=func.current_timestamp(6), 
        nullable=False
    )

    # Relationships
    class_section: Mapped["ClassSection"] = relationship("ClassSection", back_populates="schedules")
    classroom: Mapped["Classroom"] = relationship("Classroom", back_populates="schedules")
    change_logs: Mapped[list["ScheduleChangeLog"]] = relationship("ScheduleChangeLog", back_populates="schedule", cascade="all, delete-orphan")
