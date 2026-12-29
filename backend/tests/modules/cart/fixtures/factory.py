from datetime import UTC, datetime, timedelta

from sqlalchemy.ext.asyncio import AsyncSession

from src.modules.cart.hashing import hash_guest_token
from src.modules.cart.models import Cart
from tests.helpers.functions import random_string
from tests.modules.cart.fixtures.models_dto import CreateCartFixtureDTO


async def create_cart_factory(
    session_db: AsyncSession,
    new_cart: CreateCartFixtureDTO = CreateCartFixtureDTO(),
) -> Cart:
    if new_cart.user_id is not None and new_cart.guest_token_hash is not None:
        raise ValueError("Specify either user_id or guest_token_hash, not both.")

    user_id = new_cart.user_id
    guest_token_hash = new_cart.guest_token_hash
    expires_at = new_cart.expires_at

    if user_id is None and guest_token_hash is None:
        guest_token_hash = hash_guest_token(random_string(32))

    if guest_token_hash is not None and expires_at is None:
        expires_at = datetime.now(UTC) + timedelta(days=30)

    cart = Cart(
        user_id=user_id,
        guest_token_hash=guest_token_hash,
        is_urgent=False if new_cart.is_urgent is None else new_cart.is_urgent,
        expires_at=expires_at,
    )
    session_db.add(cart)
    await session_db.commit()
    await session_db.refresh(cart)
    return cart
