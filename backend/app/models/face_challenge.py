from datetime import datetime

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Index, JSON, String
from sqlalchemy.dialects.mysql import BIGINT, DATETIME
from sqlalchemy.orm import Mapped, mapped_column

from backend.app.core.database import Base


class FaceChallenge(Base):
    __tablename__ = "face_challenges"

    challenge_id: Mapped[str] = mapped_column(String(36), primary_key=True)
    user_id: Mapped[int] = mapped_column(
        BIGINT(unsigned=True),
        ForeignKey("users.user_id", ondelete="CASCADE"),
        nullable=False,
    )
    purpose: Mapped[str] = mapped_column(String(24), nullable=False)
    attendance_session_id: Mapped[int | None] = mapped_column(
        BIGINT(unsigned=True),
        ForeignKey("attendance_sessions.id", ondelete="CASCADE"),
        nullable=True,
    )
    round_type: Mapped[str | None] = mapped_column(String(16), nullable=True)
    actions: Mapped[list[str]] = mapped_column(JSON, nullable=False)
    issued_at: Mapped[datetime] = mapped_column(
        DateTime().with_variant(DATETIME(fsp=6), "mysql"),
        nullable=False,
    )
    expires_at: Mapped[datetime] = mapped_column(
        DateTime().with_variant(DATETIME(fsp=6), "mysql"),
        nullable=False,
    )
    consumed_at: Mapped[datetime | None] = mapped_column(
        DateTime().with_variant(DATETIME(fsp=6), "mysql"),
        nullable=True,
    )

    __table_args__ = (
        CheckConstraint(
            "(purpose = 'REGISTRATION' AND attendance_session_id IS NULL AND round_type IS NULL) "
            "OR (purpose = 'ATTENDANCE' AND attendance_session_id IS NOT NULL "
            "AND round_type IN ('CHECK_IN', 'CHECK_OUT'))",
            name="chk_face_challenge_scope",
        ),
        Index("idx_face_challenges_user_expiry", "user_id", "expires_at"),
        Index("idx_face_challenges_expiry", "expires_at"),
    )
