from datetime import datetime
import enum
from sqlalchemy import String, Enum, ForeignKey, LargeBinary, func, CheckConstraint, Index, UniqueConstraint
from sqlalchemy.dialects.mysql import BIGINT, DATETIME, MEDIUMBLOB
from sqlalchemy.orm import Mapped, mapped_column, relationship
from backend.app.core.database import Base

class FaceProfileStatus(str, enum.Enum):
    ACTIVE = "ACTIVE"
    REVOKED = "REVOKED"
    RE_ENROLLMENT_REQUIRED = "RE_ENROLLMENT_REQUIRED"


class FaceProfile(Base):
    __tablename__ = "face_profiles"

    id: Mapped[int] = mapped_column("face_profile_id", BIGINT(unsigned=True), key="id", primary_key=True, autoincrement=True)
    student_id: Mapped[int] = mapped_column(
        BIGINT(unsigned=True),
        ForeignKey("students.id", ondelete="RESTRICT"),
        nullable=False
    )
    registered_by: Mapped[int] = mapped_column(
        BIGINT(unsigned=True), ForeignKey("users.user_id", ondelete="RESTRICT"), nullable=False
    )
    encrypted_template: Mapped[bytes] = mapped_column(
        MEDIUMBLOB().with_variant(LargeBinary(), "sqlite"),
        nullable=False,
    )
    encryption_key_version: Mapped[str] = mapped_column(String(64), nullable=False)
    model_name: Mapped[str] = mapped_column(String(100), nullable=False)
    model_version: Mapped[str] = mapped_column(String(64), nullable=False)
    consent_version: Mapped[str] = mapped_column(String(64), nullable=False)
    consented_at: Mapped[datetime] = mapped_column(DATETIME(fsp=6), nullable=False)
    profile_status: Mapped[FaceProfileStatus] = mapped_column(
        Enum(FaceProfileStatus), default=FaceProfileStatus.ACTIVE, nullable=False
    )
    revoked_at: Mapped[datetime | None] = mapped_column(DATETIME(fsp=6), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DATETIME(fsp=6), 
        default=func.current_timestamp(6), 
        nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DATETIME(fsp=6), 
        default=func.current_timestamp(6), 
        onupdate=func.current_timestamp(6), 
        nullable=False
    )

    __table_args__ = (
        UniqueConstraint("student_id", name="uq_face_profiles_student"),
        CheckConstraint("profile_status <> 'REVOKED' OR revoked_at IS NOT NULL", name="chk_face_profiles_revoked_at"),
        Index("idx_face_profiles_status", "profile_status"),
    )

    # Relationships
    student: Mapped["Student"] = relationship("Student", back_populates="face_profile")
