from typing import Optional

from pydantic import BaseModel


class CreateSettingsFixtureDTO(BaseModel):
    telegram_chat_id: Optional[str] = None
    telegram_notifications_enabled: Optional[bool] = None
    email_notifications_enabled: Optional[bool] = None
    manager_notification_email: Optional[str] = None
    manager_email_notifications_enabled: Optional[bool] = None
    company_name: Optional[str] = None
    contact_email: Optional[str] = None
    contact_phone: Optional[str] = None
    contact_telegram: Optional[str] = None
    contact_whatsapp: Optional[str] = None
    contact_instagram: Optional[str] = None
    contact_facebook: Optional[str] = None
    contact_youtube: Optional[str] = None
    contact_tik_tok: Optional[str] = None
    site_url: Optional[str] = None
    packaging_weight_g: Optional[int] = None
    workshop_name: Optional[str] = None
    workshop_street: Optional[str] = None
    workshop_postal_code: Optional[str] = None
    workshop_city: Optional[str] = None
    workshop_country: Optional[str] = None
    workshop_hours: Optional[str] = None
