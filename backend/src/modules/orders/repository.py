from datetime import datetime
from typing import Optional, Sequence, Tuple

from sqlalchemy import asc, desc, func, or_, select, update
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from src.modules.base.repository_model import BaseRepository
from src.modules.orders.models import Order, OrderItem, OrderItemExtra, OrderPaymentStatus, OrderStatus
from src.modules.orders.models_dto import (
    OrderInsertDTO,
    OrderItemExtraInsertDTO,
    OrderItemInsertDTO,
    OrderUpdateDTO,
)

_SORT_COLUMNS = {
    "created_at": Order.created_at,
    "updated_at": Order.updated_at,
    "total_eur": Order.total_eur,
    "order_number": Order.order_number,
    "status": Order.status,
    "payment_status": Order.payment_status,
}


def escape_like_pattern(value: str) -> str:
    return value.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


class OrderRepository(BaseRepository):

    def __init__(self, session: AsyncSession):
        super().__init__(session=session, model=Order)

    @staticmethod
    def _with_items():
        return (
            selectinload(Order.items).selectinload(OrderItem.extras),
        )

    async def get_next_order_number_seq(self) -> int:
        result = await self.session.execute(select(func.nextval("order_number_seq")))
        return int(result.scalar_one())

    async def get_by_id_with_items(self, order_id: int) -> Optional[Order]:
        stmt = (
            select(Order)
            .options(*self._with_items())
            .where(Order.id == order_id)
            .execution_options(populate_existing=True)
        )
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def get_by_id_for_update(self, order_id: int) -> Optional[Order]:
        stmt = (
            select(Order)
            .where(Order.id == order_id)
            .with_for_update()
            .execution_options(populate_existing=True)
        )
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def get_by_id_and_user(self, order_id: int, user_id: int) -> Optional[Order]:
        stmt = (
            select(Order)
            .options(*self._with_items())
            .where(Order.id == order_id, Order.user_id == user_id)
            .execution_options(populate_existing=True)
        )
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def get_by_order_number(self, order_number: str) -> Optional[Order]:
        stmt = (
            select(Order)
            .options(*self._with_items())
            .where(Order.order_number == order_number)
            .execution_options(populate_existing=True)
        )
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def get_by_payment_session_id(self, session_id: str) -> Optional[Order]:
        stmt = (
            select(Order)
            .options(*self._with_items())
            .where(Order.payment_session_id == session_id)
            .execution_options(populate_existing=True)
        )
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    def create_order(self, data: OrderInsertDTO) -> Order:
        return self.add(data.model_dump())

    def create_order_item(self, data: OrderItemInsertDTO) -> OrderItem:
        item = OrderItem(**data.model_dump())
        self.session.add(item)
        return item

    def create_order_item_extra(self, data: OrderItemExtraInsertDTO) -> OrderItemExtra:
        extra = OrderItemExtra(**data.model_dump())
        self.session.add(extra)
        return extra

    async def update_order(self, order_id: int, data: OrderUpdateDTO) -> None:
        values = data.model_dump(exclude_unset=True)
        if not values:
            return
        stmt = (
            update(Order)
            .where(Order.id == order_id)
            .values(**values)
            .execution_options(synchronize_session="fetch")
        )
        await self.session.execute(stmt)

    async def update_order_if_unpaid(self, order_id: int, data: OrderUpdateDTO) -> int:
        values = data.model_dump(exclude_unset=True)
        if not values:
            return 0
        stmt = (
            update(Order)
            .where(Order.id == order_id, Order.payment_status != OrderPaymentStatus.PAID)
            .values(**values)
            .execution_options(synchronize_session="fetch")
        )
        result = await self.session.execute(stmt)
        return int(result.rowcount or 0)

    async def get_item_counts_by_order_ids(self, order_ids: Sequence[int]) -> dict[int, Tuple[int, int]]:
        if not order_ids:
            return {}
        stmt = (
            select(
                OrderItem.order_id,
                func.count(OrderItem.id),
                func.coalesce(func.sum(OrderItem.quantity), 0),
            )
            .where(OrderItem.order_id.in_(list(order_ids)))
            .group_by(OrderItem.order_id)
        )
        result = await self.session.execute(stmt)
        return {
            int(row[0]): (int(row[1]), int(row[2]))
            for row in result.all()
        }

    async def list_orders(
        self,
        *,
        user_id: Optional[int] = None,
        status: Optional[OrderStatus] = None,
        payment_status: Optional[OrderPaymentStatus] = None,
        customer_account_type: Optional[str] = None,
        is_urgent: Optional[bool] = None,
        has_customer_rope: Optional[bool] = None,
        order_number: Optional[str] = None,
        email: Optional[str] = None,
        created_from: Optional[datetime] = None,
        created_to: Optional[datetime] = None,
        search: Optional[str] = None,
        sort_by: str = "created_at",
        sort_order: str = "desc",
        skip: int = 0,
        limit: int = 50,
    ) -> Tuple[Sequence[Order], int]:
        conditions = []
        if user_id is not None:
            conditions.append(Order.user_id == user_id)
        if status is not None:
            conditions.append(Order.status == status)
        if payment_status is not None:
            conditions.append(Order.payment_status == payment_status)
        if customer_account_type:
            conditions.append(Order.customer_account_type == customer_account_type.strip().lower())
        if is_urgent is not None:
            conditions.append(Order.is_urgent.is_(is_urgent))
        if has_customer_rope is not None:
            conditions.append(Order.has_customer_rope.is_(has_customer_rope))
        if order_number:
            conditions.append(
                Order.order_number.ilike(f"%{escape_like_pattern(order_number.strip())}%", escape="\\")
            )
        if email:
            conditions.append(
                Order.customer_email.ilike(f"%{escape_like_pattern(email.strip())}%", escape="\\")
            )
        if created_from is not None:
            conditions.append(Order.created_at >= created_from)
        if created_to is not None:
            conditions.append(Order.created_at <= created_to)
        if search:
            pattern = f"%{escape_like_pattern(search.strip())}%"
            conditions.append(
                or_(
                    Order.order_number.ilike(pattern, escape="\\"),
                    Order.customer_name.ilike(pattern, escape="\\"),
                    Order.customer_email.ilike(pattern, escape="\\"),
                    Order.customer_phone.ilike(pattern, escape="\\"),
                    Order.company_name.ilike(pattern, escape="\\"),
                    Order.tracking_number.ilike(pattern, escape="\\"),
                )
            )

        count_stmt = select(func.count(Order.id))
        if conditions:
            count_stmt = count_stmt.where(*conditions)
        total = int((await self.session.scalar(count_stmt)) or 0)

        sort_col = _SORT_COLUMNS.get(sort_by, Order.created_at)
        order_expr = asc(sort_col) if sort_order == "asc" else desc(sort_col)

        stmt = select(Order)
        if conditions:
            stmt = stmt.where(*conditions)
        stmt = stmt.order_by(order_expr, desc(Order.id)).offset(skip).limit(limit)

        result = await self.session.execute(stmt)
        return result.scalars().all(), total
