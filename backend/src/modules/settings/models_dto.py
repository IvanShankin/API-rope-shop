from datetime import datetime
from typing import Optional

from pydantic import BaseModel, ConfigDict, Field

from src.modules.base.orm_dto import ORMDTO


class SettingsResponseDTO(ORMDTO):
    id: int
    telegram_chat_id: Optional[str] = None
    telegram_notifications_enabled: bool = True
    email_notifications_enabled: bool = True
    manager_notification_email: Optional[str] = None
    manager_email_notifications_enabled: bool = False
    company_name: str = "Rope Shop"
    contact_email: Optional[str] = None
    contact_phone: Optional[str] = None
    contact_telegram: Optional[str] = None
    contact_whatsapp: Optional[str] = None
    contact_instagram: Optional[str] = None
    contact_facebook: Optional[str] = None
    contact_youtube: Optional[str] = None
    contact_tik_tok: Optional[str] = None
    site_url: Optional[str] = None
    packaging_weight_g: int = 300
    workshop_name: Optional[str] = None
    workshop_street: Optional[str] = None
    workshop_postal_code: Optional[str] = None
    workshop_city: Optional[str] = None
    workshop_country: Optional[str] = None
    workshop_hours: Optional[str] = None
    created_at: datetime
    updated_at: datetime


class SettingsPublicResponseDTO(ORMDTO):
    company_name: str = "Rope Shop"
    contact_email: Optional[str] = None
    contact_phone: Optional[str] = None
    contact_telegram: Optional[str] = None
    contact_whatsapp: Optional[str] = None
    contact_instagram: Optional[str] = None
    contact_facebook: Optional[str] = None
    contact_youtube: Optional[str] = None
    contact_tik_tok: Optional[str] = None
    site_url: Optional[str] = None
    packaging_weight_g: int = 300
    workshop_name: Optional[str] = None
    workshop_street: Optional[str] = None
    workshop_postal_code: Optional[str] = None
    workshop_city: Optional[str] = None
    workshop_country: Optional[str] = None
    workshop_hours: Optional[str] = None


class SettingsUpdateDTO(BaseModel):
    telegram_chat_id: Optional[str] = None
    telegram_notifications_enabled: Optional[bool] = None
    email_notifications_enabled: Optional[bool] = None
    manager_notification_email: Optional[str] = None
    manager_email_notifications_enabled: Optional[bool] = None
    company_name: Optional[str] = Field(None, min_length=1, max_length=255)
    contact_email: Optional[str] = None
    contact_phone: Optional[str] = None
    contact_telegram: Optional[str] = None
    contact_whatsapp: Optional[str] = None
    contact_instagram: Optional[str] = None
    contact_facebook: Optional[str] = None
    contact_youtube: Optional[str] = None
    contact_tik_tok: Optional[str] = None
    site_url: Optional[str] = None
    packaging_weight_g: Optional[int] = Field(None, ge=0, le=10000)
    workshop_name: Optional[str] = Field(None, max_length=255)
    workshop_street: Optional[str] = Field(None, max_length=255)
    workshop_postal_code: Optional[str] = Field(None, max_length=50)
    workshop_city: Optional[str] = Field(None, max_length=255)
    workshop_country: Optional[str] = Field(None, max_length=100)
    workshop_hours: Optional[str] = Field(None, max_length=255)

    model_config = ConfigDict(from_attributes=True)
