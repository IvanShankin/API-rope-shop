from typing import Awaitable, Callable

import pytest_asyncio

from src.modules.auth.models import PasswordResetToken
from tests.helpers import test_crypto_context
from tests.modules.auth.fixtures.factory import create_password_reset_token_factory
from tests.modules.auth.fixtures.models_dto import CreatePasswordResetTokenFixtureDTO


@pytest_asyncio.fixture(scope="function")
async def create_password_reset_token_fixture(
    not_open_session_db,
) -> Callable[[CreatePasswordResetTokenFixtureDTO], Awaitable[PasswordResetToken]]:
    async def _factory(
        new_token: CreatePasswordResetTokenFixtureDTO = CreatePasswordResetTokenFixtureDTO(),
    ) -> PasswordResetToken:
        async with not_open_session_db() as session:
            return await create_password_reset_token_factory(
                session_db=session,
                crypto_context=test_crypto_context,
                new_token=new_token,
            )

    return _factory
