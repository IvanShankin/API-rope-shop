from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.modules.settings.models import Settings
from src.modules.settings.models_dto import SettingsResponseDTO
from tests.helpers.functions import random_string
from tests.modules.settings.fixtures.models_dto import CreateSettingsFixtureDTO


async def create_settings_factory(
    session_db: AsyncSession,
    new_settings: CreateSettingsFixtureDTO = CreateSettingsFixtureDTO(),
) -> SettingsResponseDTO:
    stmt = select(Settings).limit(1)
    res = await session_db.execute(stmt)
    settings = res.scalar_one_or_none()

    if settings is None:
        settings = Settings(
            telegram_chat_id=new_settings.telegram_chat_id,
            telegram_notifications_enabled=(
                True
                if new_settings.telegram_notifications_enabled is None
                else new_settings.telegram_notifications_enabled
            ),
            email_notifications_enabled=(
                True
                if new_settings.email_notifications_enabled is None
                else new_settings.email_notifications_enabled
            ),
            manager_notification_email=new_settings.manager_notification_email,
            manager_email_notifications_enabled=(
                False
                if new_settings.manager_email_notifications_enabled is None
                else new_settings.manager_email_notifications_enabled
            ),
            company_name=random_string() if new_settings.company_name is None else new_settings.company_name,
            contact_email=new_settings.contact_email,
            contact_phone=new_settings.contact_phone,
            contact_telegram=new_settings.contact_telegram,
            contact_whatsapp=new_settings.contact_whatsapp,
            contact_instagram=new_settings.contact_instagram,
            contact_facebook=new_settings.contact_facebook,
            contact_youtube=new_settings.contact_youtube,
            contact_tik_tok=new_settings.contact_tik_tok,
            site_url=new_settings.site_url,
            packaging_weight_g=300 if new_settings.packaging_weight_g is None else new_settings.packaging_weight_g,
            workshop_name=new_settings.workshop_name,
            workshop_street=new_settings.workshop_street,
            workshop_postal_code=new_settings.workshop_postal_code,
            workshop_city=new_settings.workshop_city,
            workshop_country=new_settings.workshop_country,
            workshop_hours=new_settings.workshop_hours,
        )
        session_db.add(settings)
    else:
        for field_name, value in new_settings.model_dump(exclude_none=True).items():
            setattr(settings, field_name, value)

    await session_db.commit()
    await session_db.refresh(settings)
    return SettingsResponseDTO.model_validate(settings)
