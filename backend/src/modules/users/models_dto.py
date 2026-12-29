from datetime import datetime
from typing import Annotated

from pydantic import (
    AfterValidator,
    AliasChoices,
    BaseModel,
    ConfigDict,
    EmailStr,
    Field,
    StringConstraints,
    field_validator,
    model_validator,
)

from src.modules.base.orm_dto import ORMDTO
from src.modules.users.models import AccountType, UserRole


def _empty_to_none(value: str | None) -> str | None:
    return value or None


UpperVatIdStr = Annotated[
    Annotated[str, StringConstraints(strip_whitespace=True, to_upper=True, max_length=50)] | None,
    AfterValidator(_empty_to_none),
]
UpperCountryCodeStr = Annotated[
    Annotated[str, StringConstraints(strip_whitespace=True, to_upper=True, max_length=2)] | None,
    AfterValidator(_empty_to_none),
]
LowerLanguageStr = Annotated[
    Annotated[str, StringConstraints(strip_whitespace=True, to_lower=True, max_length=100)] | None,
    AfterValidator(_empty_to_none),
]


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
    preferred_language: LowerLanguageStr = None
    # Опциональные поля для B2B
    company_name: str | None = Field(default=None, max_length=1000)
    vat_id: UpperVatIdStr = None
    company_phone: str | None = Field(default=None, max_length=100)
    company_website: str | None = Field(default=None, max_length=1000)
    company_info: str | None = Field(default=None, max_length=10000)
    captcha_token: str | None = None

    model_config = ConfigDict(from_attributes=True, str_strip_whitespace=True)

    @field_validator("username")
    @classmethod
    def validate_username(cls, value: str | None) -> str | None:
        if not value:
            return None
        if "@" in value:
            raise ValueError("Username cannot contain '@'")
        if any(ch.isspace() or ord(ch) < 0x20 or ord(ch) == 0x7F for ch in value):
            raise ValueError("Username cannot contain whitespace or control characters")
        return value

    @field_validator("account_type")
    @classmethod
    def validate_account_type(cls, value: AccountType) -> AccountType:
        if value == AccountType.OFFICIAL:
            raise ValueError("Account type 'official' cannot be selected during registration")
        return value


class UpdateUserProfileRequestDTO(BaseModel):
    account_type: AccountType | None = None
    full_name: str | None = Field(default=None, max_length=500)
    phone: str | None = Field(default=None, max_length=100)
    default_country_code: UpperCountryCodeStr = None
    default_city: str | None = Field(default=None, max_length=800)
    default_postal_code: str | None = Field(default=None, max_length=500)
    default_street: str | None = Field(default=None, max_length=1000)
    preferred_language: LowerLanguageStr = None
    company_name: str | None = Field(default=None, max_length=1000)
    vat_id: UpperVatIdStr = None
    company_phone: str | None = Field(default=None, max_length=100)
    company_website: str | None = Field(default=None, max_length=1000)
    company_info: str | None = Field(default=None, max_length=10000)

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    @field_validator("account_type")
    @classmethod
    def validate_account_type(cls, value: AccountType | None) -> AccountType | None:
        if value == AccountType.OFFICIAL:
            raise ValueError("Account type 'official' cannot be set via profile update")
        return value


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
    current_password: str = Field(
        min_length=1,
        validation_alias=AliasChoices("current_password", "old_password"),
    )
    new_password: str = Field(min_length=8)
    confirm_password: str | None = Field(
        default=None,
        validation_alias=AliasChoices("confirm_password", "new_password_confirm"),
    )

    model_config = ConfigDict(from_attributes=True, populate_by_name=True)

    @model_validator(mode="after")
    def validate_password_match(self):
        if self.confirm_password is not None and self.confirm_password != self.new_password:
            raise ValueError("New password and confirmation do not match")
        return self


class ChangePasswordResponse(BaseModel):
    detail: str = "Password changed successfully"
    message: str = "Password changed successfully"
