from typing import Awaitable, Callable

import pytest_asyncio

from src.modules.cart.models import Cart
from tests.modules.cart.fixtures.factory import create_cart_factory
from tests.modules.cart.fixtures.models_dto import CreateCartFixtureDTO


@pytest_asyncio.fixture(scope="function")
async def create_cart_fixture(
    not_open_session_db,
) -> Callable[[CreateCartFixtureDTO], Awaitable[Cart]]:
    async def _factory(
        new_cart: CreateCartFixtureDTO = CreateCartFixtureDTO(),
    ) -> Cart:
        async with not_open_session_db() as session:
            return await create_cart_factory(
                session_db=session,
                new_cart=new_cart,
            )

    return _factory
