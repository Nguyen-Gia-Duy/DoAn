from datetime import datetime
import enum
from typing import Any
from sqlalchemy import String, ForeignKey, Index, func
from sqlalchemy.dialects.mysql import BIGINT, DATETIME, JSON
from sqlalchemy.orm import Mapped, mapped_column, relationship
from backend.app.core.database import Base

class ScheduleChangeType(str, enum.Enum):
    CLASSROOM_CHANGED = "CLASSROOM_CHANGED"
    TIME_CHANGED = "TIME_CHANGED"
    MAKEUP_CLASS = "MAKEUP_CLASS"
    CANCELLED = "CANCELLED"

class ScheduleChangeLog(Base):
    __tablename__ = "schedule_change_logs"
    __table_args__ = (
        Index("idx_schedule_changes_actor_time", "changed_by", "changed_at"),
        Index("idx_schedule_changes_schedule_time", "schedule_id", "changed_at"),
    )

    id: Mapped[int] = mapped_column("schedule_change_id", BIGINT(unsigned=True), key="id", primary_key=True, autoincrement=True)
    schedule_id: Mapped[int] = mapped_column(
        BIGINT(unsigned=True), 
        ForeignKey("schedules.id", ondelete="CASCADE"), 
        nullable=False
    )
    changed_by_user_id: Mapped[int] = mapped_column(
        "changed_by",
        BIGINT(unsigned=True),
        ForeignKey("users.user_id", ondelete="RESTRICT"),
        nullable=False
    )
    change_reason: Mapped[str] = mapped_column(String(500), nullable=False)
    before_data: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)
    after_data: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)
    changed_at: Mapped[datetime] = mapped_column(
        DATETIME(fsp=6), 
        default=func.current_timestamp(6), 
        nullable=False
    )

    # Relationships
    schedule: Mapped["Schedule"] = relationship("Schedule", back_populates="change_logs")
    changed_by_user: Mapped["User"] = relationship("User")
