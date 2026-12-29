from decimal import Decimal
from typing import List

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from src.modules.shipping.models import (
    ShippingRate,
    ShippingZone,
    ShippingZoneCountry,
)
from src.modules.shipping.models_dto import (
    ShippingRateResponseDTO,
    ShippingZoneResponseDTO,
)
from src.tools.init_shipping import init_shipping
from tests.helpers.functions import random_string
from tests.modules.shipping.fixtures.models_dto import (
    CreateShippingRateFixtureDTO,
    CreateShippingZoneCountryFixtureDTO,
    CreateShippingZoneFixtureDTO,
)


async def create_shipping_zone_factory(
    session_db: AsyncSession,
    new_zone: CreateShippingZoneFixtureDTO = CreateShippingZoneFixtureDTO(),
) -> ShippingZoneResponseDTO:
    if new_zone.index is None:
        max_idx = (
            await session_db.execute(select(func.coalesce(func.max(ShippingZone.index), 0)))
        ).scalar_one()
        index = max_idx + 1
    else:
        index = new_zone.index

    zone = ShippingZone(
        code=random_string(6).upper() if new_zone.code is None else new_zone.code,
        name=random_string() if new_zone.name is None else new_zone.name,
        free_shipping_threshold_eur=new_zone.free_shipping_threshold_eur,
        is_default=False if new_zone.is_default is None else new_zone.is_default,
        is_active=True if new_zone.is_active is None else new_zone.is_active,
        index=index,
    )
    session_db.add(zone)
    await session_db.commit()

    result = await session_db.execute(
        select(ShippingZone)
        .where(ShippingZone.id == zone.id)
        .options(
            selectinload(ShippingZone.countries),
            selectinload(ShippingZone.rates),
        )
    )
    loaded_zone = result.scalar_one()
    return ShippingZoneResponseDTO.model_validate(loaded_zone)


async def create_shipping_zone_country_factory(
    session_db: AsyncSession,
    new_country: CreateShippingZoneCountryFixtureDTO = CreateShippingZoneCountryFixtureDTO(),
) -> ShippingZoneCountry:
    if new_country.zone_id is None:
        zone = await create_shipping_zone_factory(session_db=session_db)
        zone_id = zone.id
    else:
        zone_id = new_country.zone_id

    country = ShippingZoneCountry(
        zone_id=zone_id,
        country_code=(
            random_string(2).upper()
            if new_country.country_code is None
            else new_country.country_code
        ),
    )
    session_db.add(country)
    await session_db.commit()
    await session_db.refresh(country)
    return country


async def create_shipping_rate_factory(
    session_db: AsyncSession,
    new_rate: CreateShippingRateFixtureDTO = CreateShippingRateFixtureDTO(),
) -> ShippingRateResponseDTO:
    if new_rate.zone_id is None:
        zone = await create_shipping_zone_factory(session_db=session_db)
        zone_id = zone.id
    else:
        zone_id = new_rate.zone_id

    rate = ShippingRate(
        zone_id=zone_id,
        max_weight_g=2000 if new_rate.max_weight_g is None else new_rate.max_weight_g,
        price_eur=Decimal("6.19") if new_rate.price_eur is None else new_rate.price_eur,
        is_active=True if new_rate.is_active is None else new_rate.is_active,
    )
    session_db.add(rate)
    await session_db.commit()
    await session_db.refresh(rate)
    return ShippingRateResponseDTO.model_validate(rate)


async def seed_default_shipping_factory(
    session_db: AsyncSession,
) -> List[ShippingZoneResponseDTO]:
    await init_shipping(session=session_db)
    result = await session_db.execute(
        select(ShippingZone)
        .options(
            selectinload(ShippingZone.countries),
            selectinload(ShippingZone.rates),
        )
        .order_by(ShippingZone.index)
    )
    return [ShippingZoneResponseDTO.model_validate(zone) for zone in result.scalars().all()]
