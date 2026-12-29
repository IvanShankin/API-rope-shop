from typing import Optional
from pydantic import BaseModel
from src.modules.users.models import AccountType, UserRole


class CreateUserFixtureDTO(BaseModel):
    email: Optional[str] = None
    username: Optional[str] = None
    password: Optional[str] = None
    role: Optional[UserRole] = None
    account_type: Optional[AccountType] = None
    is_active: Optional[bool] = None
    full_name: Optional[str] = None
    phone: Optional[str] = None
    default_country_code: Optional[str] = None
    default_city: Optional[str] = None
    default_postal_code: Optional[str] = None
    default_street: Optional[str] = None
    preferred_language: Optional[str] = None
    company_name: Optional[str] = None
    vat_id: Optional[str] = None
    company_phone: Optional[str] = None
    company_website: Optional[str] = None
    company_info: Optional[str] = None
    email_verified: Optional[bool] = None
