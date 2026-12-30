import enum
from datetime import datetime
from typing import TYPE_CHECKING, List

from sqlalchemy import DateTime, String, Integer, func, Boolean, Enum, Index, text
from sqlalchemy.orm import relationship, Mapped, mapped_column

from src.core.database.database import Base


if TYPE_CHECKING:
    from src.modules.refresh_tokens.models import RefreshToken


class UserRole(str, enum.Enum):
    ADMIN = "admin"
    USER = "user"


class AccountType(str, enum.Enum):
    B2B = "b2b"
    B2C = "b2c"
    OFFICIAL = "official"  # служебный


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    email: Mapped[str] = mapped_column(String(255), unique=True, nullable=False)
    username: Mapped[str | None] = mapped_column(String(255), unique=True, nullable=True)
    role: Mapped[UserRole] = mapped_column(
        Enum(
            UserRole,
            values_callable=lambda x: [e.value for e in x],
            name="role"
        ),
        nullable=False, default=UserRole.USER
    )
    account_type: Mapped[AccountType] = mapped_column(
        Enum(
            AccountType,
            values_callable=lambda x: [e.value for e in x],
            name="account_type",
            native_enum=False,
            length=50,
        ),
        nullable=False,
        default=AccountType.B2C,
        server_default=AccountType.B2C.value,
    )
    hashed_password: Mapped[str | None] = mapped_column(String(255), nullable=True)  # NULL только для пользователей через Google
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    full_name: Mapped[str | None] = mapped_column(String(500), nullable=True)
    phone: Mapped[str | None] = mapped_column(String(100), nullable=True)
    default_country_code: Mapped[str | None] = mapped_column(String(2), nullable=True)
    default_city: Mapped[str | None] = mapped_column(String(800), nullable=True)
    default_postal_code: Mapped[str | None] = mapped_column(String(500), nullable=True)
    default_street: Mapped[str | None] = mapped_column(String(1000), nullable=True)
    preferred_language: Mapped[str | None] = mapped_column(String(100), nullable=True)
    # для B2B
    company_name: Mapped[str | None] = mapped_column(String(1000), nullable=True)
    vat_id: Mapped[str | None] = mapped_column(String(50), nullable=True)
    company_phone: Mapped[str | None] = mapped_column(String(100), nullable=True)
    company_website: Mapped[str | None] = mapped_column(String(1000), nullable=True)
    company_info: Mapped[str | None] = mapped_column(String(10000), nullable=True)
    email_verified: Mapped[bool] = mapped_column(
        Boolean,
        default=False,
        server_default=text("false"),
        nullable=False,
    )
    google_sub: Mapped[str | None] = mapped_column(String(1000), unique=True, nullable=True, index=True)
    token_version: Mapped[int] = mapped_column(Integer, nullable=False, default=1, server_default="1")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())
    last_login_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    refresh_tokens: Mapped[List["RefreshToken"]] = relationship("RefreshToken", back_populates="user")

    __table_args__ = (
        Index("uq_users_email_lower", func.lower(email), unique=True),
    )

