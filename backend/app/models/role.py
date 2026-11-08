from datetime import datetime
from sqlalchemy import String, UniqueConstraint, func
from sqlalchemy.dialects.mysql import BIGINT, DATETIME
from sqlalchemy.orm import Mapped, mapped_column, relationship
from backend.app.core.database import Base

class Role(Base):
    __tablename__ = "roles"
    __table_args__ = (UniqueConstraint("role_code", name="uq_roles_role_code"),)

    id: Mapped[int] = mapped_column("role_id", BIGINT(unsigned=True), key="id", primary_key=True, autoincrement=True)
    role_name: Mapped[str] = mapped_column("role_code", String(32), nullable=False)
    description: Mapped[str] = mapped_column("display_name", String(100), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DATETIME(fsp=6), 
        default=func.current_timestamp(6), 
        nullable=False
    )

    # Relationships
    user_roles: Mapped[list["UserRole"]] = relationship("UserRole", back_populates="role")
