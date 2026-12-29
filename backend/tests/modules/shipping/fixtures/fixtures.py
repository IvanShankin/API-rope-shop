from typing import Awaitable, Callable, List

import pytest_asyncio

from src.modules.shipping.models import ShippingZoneCountry
from src.modules.shipping.models_dto import (
    ShippingRateResponseDTO,
    ShippingZoneResponseDTO,
)
from tests.modules.shipping.fixtures.factory import (
    create_shipping_rate_factory,
    create_shipping_zone_country_factory,
    create_shipping_zone_factory,
    seed_default_shipping_factory,
)
from tests.modules.shipping.fixtures.models_dto import (
    CreateShippingRateFixtureDTO,
    CreateShippingZoneCountryFixtureDTO,
    CreateShippingZoneFixtureDTO,
)


@pytest_asyncio.fixture(scope="function")
async def create_shipping_zone_fixture(
    not_open_session_db,
) -> Callable[[CreateShippingZoneFixtureDTO], Awaitable[ShippingZoneResponseDTO]]:
    async def _factory(
        new_zone: CreateShippingZoneFixtureDTO = CreateShippingZoneFixtureDTO(),
    ) -> ShippingZoneResponseDTO:
        async with not_open_session_db() as session:
            return await create_shipping_zone_factory(
                session_db=session,
                new_zone=new_zone,
            )

    return _factory


@pytest_asyncio.fixture(scope="function")
async def create_shipping_zone_country_fixture(
    not_open_session_db,
) -> Callable[[CreateShippingZoneCountryFixtureDTO], Awaitable[ShippingZoneCountry]]:
    async def _factory(
        new_country: CreateShippingZoneCountryFixtureDTO = CreateShippingZoneCountryFixtureDTO(),
    ) -> ShippingZoneCountry:
        async with not_open_session_db() as session:
            return await create_shipping_zone_country_factory(
                session_db=session,
                new_country=new_country,
            )

    return _factory


@pytest_asyncio.fixture(scope="function")
async def create_shipping_rate_fixture(
    not_open_session_db,
) -> Callable[[CreateShippingRateFixtureDTO], Awaitable[ShippingRateResponseDTO]]:
    async def _factory(
        new_rate: CreateShippingRateFixtureDTO = CreateShippingRateFixtureDTO(),
    ) -> ShippingRateResponseDTO:
        async with not_open_session_db() as session:
            return await create_shipping_rate_factory(
                session_db=session,
                new_rate=new_rate,
            )

    return _factory


@pytest_asyncio.fixture(scope="function")
async def seed_default_shipping_fixture(
    not_open_session_db,
) -> Callable[[], Awaitable[List[ShippingZoneResponseDTO]]]:
    async def _factory() -> List[ShippingZoneResponseDTO]:
        async with not_open_session_db() as session:
            return await seed_default_shipping_factory(session_db=session)

    return _factory
