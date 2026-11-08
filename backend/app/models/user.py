from datetime import datetime
import enum
from sqlalchemy import String, Enum, Index, UniqueConstraint, func
from sqlalchemy.dialects.mysql import BIGINT, DATETIME
from sqlalchemy.ext.hybrid import hybrid_property
from sqlalchemy.orm import Mapped, mapped_column, relationship
from backend.app.core.database import Base

class AccountStatus(str, enum.Enum):
    ACTIVE = "ACTIVE"
    PENDING = "PENDING"
    DISABLED = "DISABLED"
    LOCKED = "LOCKED"

class User(Base):
    __tablename__ = "users"

    user_id: Mapped[int] = mapped_column("user_id", BIGINT(unsigned=True), primary_key=True, autoincrement=True)
    email: Mapped[str] = mapped_column("email", String(254), nullable=False)
    password_hash: Mapped[str] = mapped_column("password_hash", String(255), nullable=False)
    display_name: Mapped[str] = mapped_column("display_name", String(160), nullable=False)
    phone_number: Mapped[str | None] = mapped_column("phone_number", String(32), nullable=True)
    account_status: Mapped[AccountStatus] = mapped_column(
        "account_status",
        Enum(AccountStatus),
        default=AccountStatus.PENDING,
        nullable=False,
    )
    last_login_at: Mapped[datetime | None] = mapped_column("last_login_at", DATETIME(fsp=6), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        "created_at",
        DATETIME(fsp=6),
        default=func.current_timestamp(6),
        nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        "updated_at",
        DATETIME(fsp=6),
        default=func.current_timestamp(6),
        onupdate=func.current_timestamp(6),
        nullable=False
    )

    __table_args__ = (
        UniqueConstraint("email", name="uq_users_email"),
        Index("idx_users_status", "account_status"),
    )

    @hybrid_property
    def id(self) -> int:
        return self.user_id

    @id.setter
    def id(self, val: int):
        self.user_id = val

    @id.expression
    def id_expression(cls):
        return cls.user_id

    @hybrid_property
    def full_name(self) -> str:
        return self.display_name

    @full_name.setter
    def full_name(self, val: str):
        self.display_name = val

    @hybrid_property
    def phone(self) -> str | None:
        return self.phone_number

    @phone.setter
    def phone(self, val: str | None):
        self.phone_number = val

    @hybrid_property
    def username(self) -> str:
        return self.email.split("@")[0] if self.email else ""

    @username.expression
    def username_expression(cls):
        return func.substring_index(cls.email, "@", 1)

    @hybrid_property
    def avatar_url(self) -> str | None:
        return None

    @avatar_url.setter
    def avatar_url(self, val: str | None):
        return None

    user_roles: Mapped[list["UserRole"]] = relationship("UserRole", back_populates="user", cascade="all, delete-orphan", foreign_keys="[UserRole.user_id]")
    sessions: Mapped[list["UserSession"]] = relationship("UserSession", back_populates="user", cascade="all, delete-orphan", foreign_keys="[UserSession.user_id]")
    student: Mapped["Student | None"] = relationship("Student", back_populates="user", uselist=False, cascade="all, delete-orphan", foreign_keys="[Student.user_id]")
    lecturer: Mapped["Lecturer | None"] = relationship("Lecturer", back_populates="user", uselist=False, cascade="all, delete-orphan", foreign_keys="[Lecturer.user_id]")
    email_otps: Mapped[list["EmailOTP"]] = relationship("EmailOTP", back_populates="user", cascade="all, delete-orphan", foreign_keys="[EmailOTP.user_id]")
    audit_logs: Mapped[list["AuditLog"]] = relationship("AuditLog", back_populates="user", foreign_keys="[AuditLog.user_id]")
