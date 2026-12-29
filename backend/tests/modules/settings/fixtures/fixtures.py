from typing import Awaitable, Callable

import pytest_asyncio

from src.modules.settings.models_dto import SettingsResponseDTO
from tests.modules.settings.fixtures.factory import create_settings_factory
from tests.modules.settings.fixtures.models_dto import CreateSettingsFixtureDTO


@pytest_asyncio.fixture(scope="function")
async def create_settings_fixture(
    not_open_session_db,
) -> Callable[[CreateSettingsFixtureDTO], Awaitable[SettingsResponseDTO]]:
    async def _factory(
        new_settings: CreateSettingsFixtureDTO = CreateSettingsFixtureDTO(),
    ) -> SettingsResponseDTO:
        async with not_open_session_db() as session:
            return await create_settings_factory(
                session_db=session,
                new_settings=new_settings,
            )

    return _factory
