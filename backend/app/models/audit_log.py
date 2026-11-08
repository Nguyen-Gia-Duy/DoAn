from datetime import datetime
from typing import Any
from sqlalchemy import String, ForeignKey, Index, func
from sqlalchemy.dialects.mysql import BIGINT, DATETIME, JSON
from sqlalchemy.orm import Mapped, mapped_column, relationship
from backend.app.core.database import Base

class AuditLog(Base):
    __tablename__ = "audit_logs"

    id: Mapped[int] = mapped_column("audit_log_id", BIGINT(unsigned=True), key="id", primary_key=True, autoincrement=True)
    user_id: Mapped[int | None] = mapped_column(
        "actor_user_id",
        BIGINT(unsigned=True),
        ForeignKey("users.user_id", ondelete="SET NULL"),
        nullable=True,
    )
    action: Mapped[str] = mapped_column("action_code", String(64), nullable=False)
    entity_type: Mapped[str] = mapped_column(String(64), nullable=False)
    entity_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    details: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
    ip_address: Mapped[str | None] = mapped_column(String(45), nullable=True)
    request_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        "occurred_at",
        DATETIME(fsp=6),
        default=func.current_timestamp(6), 
        nullable=False
    )

    __table_args__ = (
        Index("idx_audit_logs_action_time", "action_code", "occurred_at"),
        Index("idx_audit_logs_actor_time", "actor_user_id", "occurred_at"),
        Index("idx_audit_logs_entity_time", "entity_type", "entity_id", "occurred_at"),
    )

    # Relationships
    user: Mapped["User | None"] = relationship("User", back_populates="audit_logs")
