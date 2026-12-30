from datetime import datetime, UTC
from typing import List, Optional, Sequence

from sqlalchemy import delete, select, update
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from src.modules.base.repository_model import BaseRepository
from src.modules.cart.models import Cart, CartItem, CartItemExtra
from src.modules.cart.models_dto import CartInsertDTO, CartItemInsertDTO, CartPatchDTO


class CartRepository(BaseRepository):

    def __init__(self, session: AsyncSession):
        super().__init__(session=session, model=Cart)

    @staticmethod
    def _with_items():
        return (
            selectinload(Cart.items).selectinload(CartItem.extras),
        )

    async def get_by_id_with_items(
        self,
        cart_id: int,
        *,
        for_update: bool = False,
    ) -> Optional[Cart]:
        stmt = (
            select(Cart)
            .options(*self._with_items())
            .where(Cart.id == cart_id)
            .execution_options(populate_existing=True)
        )
        if for_update:
            stmt = stmt.with_for_update()
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def get_by_user_id(
        self,
        user_id: int,
        include_items: bool = True,
        *,
        for_update: bool = False,
    ) -> Optional[Cart]:
        stmt = select(Cart).where(Cart.user_id == user_id)
        if include_items:
            stmt = stmt.options(*self._with_items()).execution_options(populate_existing=True)
        if for_update:
            stmt = stmt.with_for_update()
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def get_by_guest_token_hash(
        self,
        guest_token_hash: str,
        include_items: bool = True,
        *,
        for_update: bool = False,
    ) -> Optional[Cart]:
        now = datetime.now(UTC)
        stmt = select(Cart).where(
            Cart.guest_token_hash == guest_token_hash,
            (Cart.expires_at.is_(None) | (Cart.expires_at >= now)),
        )
        if include_items:
            stmt = stmt.options(*self._with_items()).execution_options(populate_existing=True)
        if for_update:
            stmt = stmt.with_for_update()
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    def create_cart(self, data: CartInsertDTO) -> Cart:
        return self.add(data.model_dump())

    async def update_cart(self, cart_id: int, data: CartPatchDTO) -> None:
        values = data.model_dump(exclude_unset=True)
        if not values:
            return
        stmt = (
            update(Cart)
            .where(Cart.id == cart_id)
            .values(**values)
            .execution_options(synchronize_session="fetch")
        )
        await self.session.execute(stmt)

    async def delete_cart(self, cart_id: int) -> None:
        await self.session.execute(delete(Cart).where(Cart.id == cart_id))

    async def delete_expired_guest_carts(self) -> int:
        now = datetime.now(UTC)
        stmt = (
            delete(Cart)
            .where(
                Cart.user_id.is_(None),
                Cart.expires_at.is_not(None),
                Cart.expires_at < now,
            )
        )
        result = await self.session.execute(stmt)
        return int(result.rowcount or 0)


class CartItemRepository(BaseRepository):

    def __init__(self, session: AsyncSession):
        super().__init__(session=session, model=CartItem)

    async def get_by_id_and_cart(self, item_id: int, cart_id: int) -> Optional[CartItem]:
        stmt = (
            select(CartItem)
            .options(selectinload(CartItem.extras))
            .where(CartItem.id == item_id, CartItem.cart_id == cart_id)
        )
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def get_by_cart_and_hash(self, cart_id: int, config_hash: str) -> Optional[CartItem]:
        stmt = (
            select(CartItem)
            .options(selectinload(CartItem.extras))
            .where(CartItem.cart_id == cart_id, CartItem.config_hash == config_hash)
        )
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    def create_item(self, data: CartItemInsertDTO) -> CartItem:
        return self.add(data.model_dump())

    def add_extras(self, cart_item_id: int, extra_ids: Sequence[int]) -> List[CartItemExtra]:
        created: List[CartItemExtra] = []
        for extra_id in sorted({int(e) for e in extra_ids}):
            obj = CartItemExtra(cart_item_id=cart_item_id, extra_id=extra_id)
            self.session.add(obj)
            created.append(obj)
        return created

    async def update_quantity(self, item_id: int, quantity: int) -> None:
        stmt = (
            update(CartItem)
            .where(CartItem.id == item_id)
            .values(quantity=quantity)
            .execution_options(synchronize_session="fetch")
        )
        await self.session.execute(stmt)

    async def delete_item(self, item_id: int) -> None:
        await self.session.execute(delete(CartItem).where(CartItem.id == item_id))

    async def delete_by_cart_id(self, cart_id: int) -> None:
        await self.session.execute(delete(CartItem).where(CartItem.cart_id == cart_id))
