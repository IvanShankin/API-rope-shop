from datetime import datetime
from typing import Any

from pydantic import EmailStr, BaseModel, ConfigDict, Field, field_validator, model_validator

from src.modules.base.orm_dto import ORMDTO
from src.modules.users.models import AccountType, UserRole


class UserDTO(ORMDTO):
    id: int
    email: EmailStr
    username: str | None = None
    role: UserRole
    account_type: AccountType
    hashed_password: str | None = None
    is_active: bool
    full_name: str | None = None
    phone: str | None = None
    default_country_code: str | None = None
    default_city: str | None = None
    default_postal_code: str | None = None
    default_street: str | None = None
    preferred_language: str | None = None
    company_name: str | None = None
    vat_id: str | None = None
    company_phone: str | None = None
    company_website: str | None = None
    company_info: str | None = None
    email_verified: bool
    google_sub: str | None = None
    created_at: datetime
    updated_at: datetime
    last_login_at: datetime | None = None

    @property
    def has_password(self) -> bool:
        return bool(self.hashed_password)

    @property
    def google_linked(self) -> bool:
        return bool(self.google_sub)


class UserResponse(ORMDTO):
    id: int
    email: EmailStr
    username: str | None = None
    role: UserRole
    account_type: AccountType
    full_name: str | None = None
    phone: str | None = None
    default_country_code: str | None = None
    default_city: str | None = None
    default_postal_code: str | None = None
    default_street: str | None = None
    preferred_language: str | None = None
    company_name: str | None = None
    vat_id: str | None = None
    company_phone: str | None = None
    company_website: str | None = None
    company_info: str | None = None
    email_verified: bool
    has_password: bool
    google_linked: bool
    created_at: datetime
    last_login_at: datetime | None = None


class RegisterUserRequestDTO(BaseModel):
    email: EmailStr
    username: str | None = Field(default=None, max_length=64)
    password: str = Field(min_length=8)
    account_type: AccountType = AccountType.B2C
    full_name: str | None = Field(default=None, max_length=500)
    phone: str | None = Field(default=None, max_length=100)
    preferred_language: str | None = Field(default=None, max_length=100)
    # Опциональные поля для B2B
    company_name: str | None = Field(default=None, max_length=1000)
    vat_id: str | None = Field(default=None, max_length=50)
    company_phone: str | None = Field(default=None, max_length=100)
    company_website: str | None = Field(default=None, max_length=1000)
    company_info: str | None = Field(default=None, max_length=10000)
    captcha_token: str | None = None

    model_config = ConfigDict(from_attributes=True)

    @field_validator("email", mode="before")
    @classmethod
    def normalize_email(cls, value: Any) -> Any:
        if isinstance(value, str):
            return value.strip().lower()
        return value

    @field_validator("username", mode="before")
    @classmethod
    def validate_username(cls, value: Any) -> Any:
        if value is None:
            return None
        if not isinstance(value, str):
            return value
        cleaned = value.strip()
        if not cleaned:
            return None
        if "@" in cleaned:
            raise ValueError("Username cannot contain '@'")
        if any(ch.isspace() or ord(ch) < 0x20 or ord(ch) == 0x7F for ch in cleaned):
            raise ValueError("Username cannot contain whitespace or control characters")
        return cleaned

    @field_validator("account_type")
    @classmethod
    def validate_account_type(cls, value: AccountType) -> AccountType:
        if value == AccountType.OFFICIAL:
            raise ValueError("Account type 'official' cannot be selected during registration")
        return value

    @field_validator("vat_id", mode="before")
    @classmethod
    def normalize_vat_id(cls, value: Any) -> Any:
        if not isinstance(value, str):
            return value
        cleaned = value.strip().upper()
        return cleaned or None

    @field_validator("preferred_language", mode="before")
    @classmethod
    def normalize_language(cls, value: Any) -> Any:
        if not isinstance(value, str):
            return value
        cleaned = value.strip().lower()
        return cleaned or None


class UpdateUserProfileRequestDTO(BaseModel):
    account_type: AccountType | None = None
    full_name: str | None = Field(default=None, max_length=500)
    phone: str | None = Field(default=None, max_length=100)
    default_country_code: str | None = Field(default=None, max_length=2)
    default_city: str | None = Field(default=None, max_length=800)
    default_postal_code: str | None = Field(default=None, max_length=500)
    default_street: str | None = Field(default=None, max_length=1000)
    preferred_language: str | None = Field(default=None, max_length=100)
    company_name: str | None = Field(default=None, max_length=1000)
    vat_id: str | None = Field(default=None, max_length=50)
    company_phone: str | None = Field(default=None, max_length=100)
    company_website: str | None = Field(default=None, max_length=1000)
    company_info: str | None = Field(default=None, max_length=10000)

    model_config = ConfigDict(extra="forbid")

    @field_validator("account_type")
    @classmethod
    def validate_account_type(cls, value: AccountType | None) -> AccountType | None:
        if value == AccountType.OFFICIAL:
            raise ValueError("Account type 'official' cannot be set via profile update")
        return value

    @field_validator("vat_id", "default_country_code", mode="before")
    @classmethod
    def normalize_upper_optional(cls, value: Any) -> Any:
        if not isinstance(value, str):
            return value
        cleaned = value.strip().upper()
        return cleaned or None

    @field_validator("preferred_language", mode="before")
    @classmethod
    def normalize_language(cls, value: Any) -> Any:
        if not isinstance(value, str):
            return value
        cleaned = value.strip().lower()
        return cleaned or None


class CreateUserDTO(BaseModel):
    email: str
    username: str | None = None
    account_type: AccountType = AccountType.B2C
    hashed_password: str | None = None
    full_name: str | None = None
    phone: str | None = None
    default_country_code: str | None = None
    default_city: str | None = None
    default_postal_code: str | None = None
    default_street: str | None = None
    preferred_language: str | None = None
    company_name: str | None = None
    vat_id: str | None = None
    company_phone: str | None = None
    company_website: str | None = None
    company_info: str | None = None
    email_verified: bool = False
    google_sub: str | None = None


class ChangePasswordDTO(BaseModel):
    current_password: str = Field(min_length=1)
    new_password: str = Field(min_length=8)
    confirm_password: str | None = None

    model_config = ConfigDict(from_attributes=True, populate_by_name=True)

    @model_validator(mode="before")
    @classmethod
    def populate_aliases(cls, data: Any) -> Any:
        if isinstance(data, dict):
            if "current_password" not in data and "old_password" in data:
                data["current_password"] = data["old_password"]
            if "confirm_password" not in data and "new_password_confirm" in data:
                data["confirm_password"] = data["new_password_confirm"]
        return data

    @model_validator(mode="after")
    def validate_password_match(self):
        if self.confirm_password is not None and self.confirm_password != self.new_password:
            raise ValueError("New password and confirmation do not match")
        return self


class ChangePasswordResponse(BaseModel):
    detail: str = "Password changed successfully"
    message: str = "Password changed successfully"
