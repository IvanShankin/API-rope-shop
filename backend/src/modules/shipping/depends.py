from fastapi import Depends
from sqlalchemy.ext.asyncio import AsyncSession

from src.core.database.database import get_db
from src.modules.settings.depends import get_settings_service
from src.modules.settings.service import SettingsService
from src.modules.shipping.repository import (
    ShippingRateRepository,
    ShippingZoneCountryRepository,
    ShippingZoneRepository,
)
from src.modules.shipping.service import ShippingService


def get_shipping_service(
    session: AsyncSession = Depends(get_db),
    settings_service: SettingsService = Depends(get_settings_service),
) -> ShippingService:
    return ShippingService(
        zone_repo=ShippingZoneRepository(session=session),
        country_repo=ShippingZoneCountryRepository(session=session),
        rate_repo=ShippingRateRepository(session=session),
        session_db=session,
        settings_service=settings_service,
    )
