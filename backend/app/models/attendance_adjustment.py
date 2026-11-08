from datetime import datetime
from sqlalchemy import String, Enum, ForeignKey, CheckConstraint, Index, func
from sqlalchemy.dialects.mysql import BIGINT, DATETIME
from sqlalchemy.orm import Mapped, mapped_column, relationship
from backend.app.core.database import Base
from backend.app.models.attendance_record import AttendanceStatus
from backend.app.models.attendance_round_record import AttendanceRoundType

class AttendanceAdjustment(Base):
    __tablename__ = "attendance_adjustments"

    id: Mapped[int] = mapped_column("attendance_adjustment_id", BIGINT(unsigned=True), key="id", primary_key=True, autoincrement=True)
    attendance_record_id: Mapped[int] = mapped_column(
        BIGINT(unsigned=True), 
        ForeignKey("attendance_records.id", ondelete="CASCADE"), 
        nullable=False
    )
    changed_by: Mapped[int] = mapped_column(
        BIGINT(unsigned=True),
        ForeignKey("users.user_id", ondelete="RESTRICT"),
        nullable=False
    )
    old_status: Mapped[AttendanceStatus] = mapped_column(Enum(AttendanceStatus), nullable=False)
    new_status: Mapped[AttendanceStatus] = mapped_column(
        Enum(AttendanceStatus), 
        nullable=False
    )
    reason: Mapped[str] = mapped_column(String(500), nullable=False)
    round_type: Mapped[AttendanceRoundType | None] = mapped_column(
        Enum(AttendanceRoundType), nullable=True
    )
    changed_at: Mapped[datetime] = mapped_column(
        DATETIME(fsp=6), 
        default=func.current_timestamp(6), 
        nullable=False
    )

    __table_args__ = (
        CheckConstraint("old_status <> new_status", name="chk_attendance_adjustments_changed"),
        Index("idx_attendance_adjustments_actor_time", "changed_by", "changed_at"),
        Index("idx_attendance_adjustments_record_time", "attendance_record_id", "changed_at"),
    )

    # Relationships
    attendance_record: Mapped["AttendanceRecord"] = relationship("AttendanceRecord", back_populates="adjustments")
    changed_by_user: Mapped["User"] = relationship("User")
