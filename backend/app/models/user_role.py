from datetime import datetime
from sqlalchemy import ForeignKey, Index, func
from sqlalchemy.dialects.mysql import BIGINT, DATETIME
from sqlalchemy.orm import Mapped, mapped_column, relationship
from backend.app.core.database import Base

class UserRole(Base):
    __tablename__ = "user_roles"
    __table_args__ = (Index("idx_user_roles_role", "role_id", "user_id"),)

    user_id: Mapped[int] = mapped_column(
        BIGINT(unsigned=True),
        ForeignKey("users.user_id", ondelete="CASCADE"),
        primary_key=True,
        nullable=False
    )
    role_id: Mapped[int] = mapped_column(
        BIGINT(unsigned=True), 
        ForeignKey("roles.id", ondelete="RESTRICT"),
        primary_key=True,
        nullable=False
    )
    assigned_at: Mapped[datetime] = mapped_column(
        DATETIME(fsp=6), 
        default=func.current_timestamp(6), 
        nullable=False
    )
    assigned_by: Mapped[int | None] = mapped_column(
        BIGINT(unsigned=True), ForeignKey("users.user_id", ondelete="SET NULL"), nullable=True
    )

    # Relationships
    user: Mapped["User"] = relationship("User", back_populates="user_roles", foreign_keys=[user_id])
    assigner: Mapped["User | None"] = relationship("User", foreign_keys=[assigned_by])
    role: Mapped["Role"] = relationship("Role", back_populates="user_roles")
