import asyncio
import logging
from typing import Optional

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from src.core.config import Config
from src.core.database.locks import LOCK_ID_INIT_SHIPPING, acquire_advisory_lock
import src.modules.db_models  # noqa: F401 - ensure all ORM models are registered
from src.modules.shipping.constants import DEFAULT_SHIPPING_ZONES
from src.modules.shipping.models import (
    ShippingRate,
    ShippingZone,
    ShippingZoneCountry,
)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger("init_shipping")


async def init_shipping(
    session: Optional[AsyncSession] = None,
    config: Optional[Config] = None,
) -> None:
    """
    Заполняет начальные зоны и тарифы DHL (DE, CZ, EU по умолчанию) только если
    таблица shipping_zones пуста. Существующие настройки администратора не перезаписывает.
    """
    conf = config or Config()

    if session is not None:
        await _seed_shipping_if_empty(session)
        return

    async_session_factory = conf.db_connection.session_local
    async with async_session_factory() as local_session:
        await _seed_shipping_if_empty(local_session)


async def _seed_shipping_if_empty(session: AsyncSession) -> None:
    await acquire_advisory_lock(session, LOCK_ID_INIT_SHIPPING)

    existing = (await session.execute(select(ShippingZone.id).limit(1))).scalar_one_or_none()
    if existing is not None:
        logger.info("Shipping zones already exist (id=%s). Skipping seed.", existing)
        await session.commit()
        return

    logger.info("No shipping zones found. Seeding default DHL zones (DE, CZ, EU)...")
    try:
        for zone_data in DEFAULT_SHIPPING_ZONES:
            zone = ShippingZone(
                code=zone_data["code"],
                name=zone_data["name"],
                free_shipping_threshold_eur=zone_data["free_shipping_threshold_eur"],
                is_default=zone_data["is_default"],
                is_active=zone_data["is_active"],
                index=zone_data["index"],
            )
            session.add(zone)
            await session.flush()

            for country_code in zone_data["countries"]:
                session.add(
                    ShippingZoneCountry(
                        zone_id=zone.id,
                        country_code=country_code,
                    )
                )

            for max_weight_g, price_eur in zone_data["rates"]:
                session.add(
                    ShippingRate(
                        zone_id=zone.id,
                        max_weight_g=max_weight_g,
                        price_eur=price_eur,
                        is_active=True,
                    )
                )

        await session.commit()
        logger.info("Default shipping zones seeded successfully.")
    except IntegrityError:
        await session.rollback()
        logger.info("Shipping zones were seeded concurrently by another process.")


def main() -> None:
    """Точка входа при вызове скрипта из консоли."""
    asyncio.run(init_shipping())


if __name__ == "__main__":
    main()
