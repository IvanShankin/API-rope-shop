import hashlib
from datetime import UTC, datetime, timedelta

from passlib.context import CryptContext
from sqlalchemy.ext.asyncio import AsyncSession

from src.modules.auth.models import PasswordResetToken
from tests.helpers.functions import random_string
from tests.modules.auth.fixtures.models_dto import CreatePasswordResetTokenFixtureDTO
from tests.modules.users.fixtures.factory import create_user_factory


async def create_password_reset_token_factory(
    session_db: AsyncSession,
    crypto_context: CryptContext,
    new_token: CreatePasswordResetTokenFixtureDTO = CreatePasswordResetTokenFixtureDTO(),
) -> PasswordResetToken:
    if new_token.user_id is None:
        user = await create_user_factory(
            session_db=session_db,
            crypto_context=crypto_context,
        )
        user_id = user.id
    else:
        user_id = new_token.user_id

    token_hash = (
        hashlib.sha256(random_string(32).encode("utf-8")).hexdigest()
        if new_token.token_hash is None
        else new_token.token_hash
    )
    expires_at = (
        datetime.now(UTC) + timedelta(minutes=30)
        if new_token.expires_at is None
        else new_token.expires_at
    )

    reset_token = PasswordResetToken(
        user_id=user_id,
        token_hash=token_hash,
        expires_at=expires_at,
        used_at=new_token.used_at,
    )
    session_db.add(reset_token)
    await session_db.commit()
    await session_db.refresh(reset_token)
    return reset_token
