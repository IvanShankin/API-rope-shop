import uuid
from datetime import datetime, UTC, timedelta
from typing import Tuple

import pytest_asyncio
from jose import jwt

from tests.helpers import test_crypto_context
from tests.modules.users.fixtures.models_dto import CreateUserFixtureDTO
from src.core.config import Config
from src.modules.auth.token_service import (
    JWT_AUDIENCE,
    JWT_ISSUER,
    JWT_TYPE_ACCESS,
)
from src.modules.users.models_dto import UserDTO
from tests.modules.users.fixtures.factory import create_user_factory


def create_accesses_token(
    user_id: int,
    conf: Config,
    *,
    token_version: int = 1,
) -> str:
    now = datetime.now(UTC)
    expire = now + timedelta(minutes=conf.tokens.access_token_expire_minutes)
    to_encode = {
        "sub": str(user_id),
        "typ": JWT_TYPE_ACCESS,
        "iss": JWT_ISSUER,
        "aud": JWT_AUDIENCE,
        "iat": now,
        "jti": uuid.uuid4().hex,
        "tv": int(token_version),
        "exp": expire,
    }

    return jwt.encode(
        to_encode,
        conf.env.secret_key,
        algorithm=conf.tokens.algorithm
    )


@pytest_asyncio.fixture(scope="function")
async def create_user_fixture(
    config_fix: Config,
    not_open_session_db
):
    """
    :return: Возвращает функцию -> функция возвращает `UserDTO` и `access_token`
    """

    async def _factory(
        new_user: CreateUserFixtureDTO = CreateUserFixtureDTO(),
    ) -> Tuple[UserDTO, str]:
        async with not_open_session_db() as session:
            user = await create_user_factory(
                session_db=session,
                crypto_context=test_crypto_context,
                new_user=new_user,
            )

            access_token = create_accesses_token(
                user.id,
                config_fix,
                token_version=user.token_version,
            )

            return user, access_token

    return _factory