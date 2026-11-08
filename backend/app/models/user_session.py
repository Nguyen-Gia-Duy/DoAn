from datetime import datetime
from sqlalchemy import String, CHAR as GenericChar, ForeignKey, func, CheckConstraint, Index, UniqueConstraint
from sqlalchemy.dialects.mysql import BIGINT, DATETIME, CHAR
from sqlalchemy.orm import Mapped, mapped_column, relationship
from backend.app.core.database import Base

class UserSession(Base):
    __tablename__ = "user_sessions"

    id: Mapped[int] = mapped_column("user_session_id", BIGINT(unsigned=True), key="id", primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(
        BIGINT(unsigned=True),
        ForeignKey("users.user_id", ondelete="CASCADE"),
        nullable=False,
    )
    token_hash: Mapped[str] = mapped_column(
        CHAR(64, charset="ascii", collation="ascii_bin").with_variant(GenericChar(64), "sqlite"),
        nullable=False,
    )
    ip_address: Mapped[str | None] = mapped_column(String(45), nullable=True)
    user_agent: Mapped[str | None] = mapped_column(String(512), nullable=True)
    revoked_at: Mapped[datetime | None] = mapped_column(DATETIME(fsp=6), nullable=True)
    expires_at: Mapped[datetime] = mapped_column(DATETIME(fsp=6), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DATETIME(fsp=6), 
        default=func.current_timestamp(6), 
        nullable=False
    )

    __table_args__ = (
        CheckConstraint("expires_at > created_at", name="chk_user_sessions_expiry"),
        UniqueConstraint("token_hash", name="uq_user_sessions_token_hash"),
        Index("idx_user_sessions_user_expiry", "user_id", "expires_at"),
    )

    # Relationships
    user: Mapped["User"] = relationship("User", back_populates="sessions")
