from typing import Optional, Sequence
from datetime import datetime

from sqlalchemy import select, update, delete, func, or_, desc, asc, text
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from src.modules.base.repository_model import BaseRepository
from src.modules.quote_requests.models import (
    QuoteRequest,
    QuoteRopeItem,
    QuoteServiceItem,
    QuoteExtraItem,
    QuoteRequestStatus,
    ConfiguratorType,
)
from src.modules.quote_requests.models_dto import (
    QuoteRequestInsertDTO,
    QuoteRopeItemInsertDTO,
    QuoteServiceItemInsertDTO,
    QuoteExtraItemInsertDTO,
)


def _escape_like(value: str) -> str:
    return value.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


class QuoteRequestRepository(BaseRepository):

    def __init__(self, session: AsyncSession):
        super().__init__(session=session, model=QuoteRequest)

    async def add_quote_request(self, data: QuoteRequestInsertDTO) -> QuoteRequest:
        """Добавление новой заявки."""
        return self.add(data.model_dump())

    async def get_by_id(
        self,
        request_id: int,
        include_relations: bool = True,
    ) -> QuoteRequest | None:
        """Получение заявки по ID с предзагрузкой всех позиций."""
        stmt = select(QuoteRequest).where(QuoteRequest.id == request_id)
        if include_relations:
            stmt = stmt.options(
                selectinload(QuoteRequest.rope_items),
                selectinload(QuoteRequest.service_items),
                selectinload(QuoteRequest.extra_items),
            )
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def get_by_request_number(
        self,
        request_number: str,
        include_relations: bool = True,
    ) -> QuoteRequest | None:
        """Получение заявки по номеру заявки."""
        stmt = select(QuoteRequest).where(QuoteRequest.request_number == request_number)
        if include_relations:
            stmt = stmt.options(
                selectinload(QuoteRequest.rope_items),
                selectinload(QuoteRequest.service_items),
                selectinload(QuoteRequest.extra_items),
            )
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def get_next_request_number_seq(self) -> int:
        """Получение следующего атомарного значения из последовательности PostgreSQL для номера заявки."""
        try:
            async with self.session.begin_nested():
                stmt = select(func.nextval("quote_request_number_seq"))
                result = await self.session.execute(stmt)
                return int(result.scalar_one())
        except Exception:
            await self.session.execute(
                text("CREATE SEQUENCE IF NOT EXISTS quote_request_number_seq START WITH 1 INCREMENT BY 1;")
            )
            stmt = select(func.nextval("quote_request_number_seq"))
            result = await self.session.execute(stmt)
            return int(result.scalar_one())

    async def count_requests_by_year(self, year: int) -> int:
        """Подсчет количества заявок с префиксом текущего года (для генератора номера)."""
        prefix = f"RPL-{year}-%"
        stmt = select(func.count(QuoteRequest.id)).where(QuoteRequest.request_number.like(prefix))
        result = await self.session.execute(stmt)
        return result.scalar_one() or 0

    async def get_all(
        self,
        status: Optional[QuoteRequestStatus] = None,
        configurator_type: Optional[ConfiguratorType] = None,
        name: Optional[str] = None,
        email: Optional[str] = None,
        phone: Optional[str] = None,
        request_number: Optional[str] = None,
        is_urgent: Optional[bool] = None,
        created_from: Optional[datetime] = None,
        created_to: Optional[datetime] = None,
        search: Optional[str] = None,
        sort_by: str = "created_at",
        sort_order: str = "desc",
        skip: int = 0,
        limit: int = 50,
    ) -> Sequence[QuoteRequest]:
        """Получение списка заявок с расширенной фильтрацией, сортировкой и пагинацией."""
        stmt = select(QuoteRequest).options(
            selectinload(QuoteRequest.rope_items),
            selectinload(QuoteRequest.service_items),
            selectinload(QuoteRequest.extra_items),
        )

        if status is not None:
            stmt = stmt.where(QuoteRequest.status == status)
        if configurator_type is not None:
            stmt = stmt.where(QuoteRequest.configurator_type == configurator_type)
        if name:
            stmt = stmt.where(QuoteRequest.name.ilike(f"%{_escape_like(name)}%", escape="\\"))
        if email:
            stmt = stmt.where(QuoteRequest.email.ilike(f"%{_escape_like(email)}%", escape="\\"))
        if phone:
            stmt = stmt.where(QuoteRequest.phone.ilike(f"%{_escape_like(phone)}%", escape="\\"))
        if request_number:
            stmt = stmt.where(QuoteRequest.request_number.ilike(f"%{_escape_like(request_number)}%", escape="\\"))
        if is_urgent is not None:
            stmt = stmt.where(QuoteRequest.is_urgent == is_urgent)
        if created_from is not None:
            stmt = stmt.where(QuoteRequest.created_at >= created_from)
        if created_to is not None:
            stmt = stmt.where(QuoteRequest.created_at <= created_to)

        if search:
            search_pattern = f"%{_escape_like(search)}%"
            stmt = stmt.where(
                or_(
                    QuoteRequest.request_number.ilike(search_pattern, escape="\\"),
                    QuoteRequest.name.ilike(search_pattern, escape="\\"),
                    QuoteRequest.email.ilike(search_pattern, escape="\\"),
                    QuoteRequest.phone.ilike(search_pattern, escape="\\"),
                )
            )

        ALLOWED_SORT_COLUMNS = {
            "created_at": QuoteRequest.created_at,
            "updated_at": QuoteRequest.updated_at,
            "total_price": QuoteRequest.total_price,
            "request_number": QuoteRequest.request_number,
            "status": QuoteRequest.status,
        }
        sort_key = sort_by.value if hasattr(sort_by, "value") else str(sort_by)
        sort_column = ALLOWED_SORT_COLUMNS.get(sort_key, QuoteRequest.created_at)
        order_val = sort_order.value if hasattr(sort_order, "value") else str(sort_order)
        if order_val.lower() == "asc":
            stmt = stmt.order_by(asc(sort_column))
        else:
            stmt = stmt.order_by(desc(sort_column))

        stmt = stmt.offset(skip).limit(limit)

        result = await self.session.execute(stmt)
        return result.scalars().all()

    async def count_all(
        self,
        status: Optional[QuoteRequestStatus] = None,
        configurator_type: Optional[ConfiguratorType] = None,
        name: Optional[str] = None,
        email: Optional[str] = None,
        phone: Optional[str] = None,
        request_number: Optional[str] = None,
        is_urgent: Optional[bool] = None,
        created_from: Optional[datetime] = None,
        created_to: Optional[datetime] = None,
        search: Optional[str] = None,
    ) -> int:
        """Подсчет общего числа заявок с учетом тех же фильтров, что и в get_all."""
        stmt = select(func.count(QuoteRequest.id))

        if status is not None:
            stmt = stmt.where(QuoteRequest.status == status)
        if configurator_type is not None:
            stmt = stmt.where(QuoteRequest.configurator_type == configurator_type)
        if name:
            stmt = stmt.where(QuoteRequest.name.ilike(f"%{_escape_like(name)}%", escape="\\"))
        if email:
            stmt = stmt.where(QuoteRequest.email.ilike(f"%{_escape_like(email)}%", escape="\\"))
        if phone:
            stmt = stmt.where(QuoteRequest.phone.ilike(f"%{_escape_like(phone)}%", escape="\\"))
        if request_number:
            stmt = stmt.where(QuoteRequest.request_number.ilike(f"%{_escape_like(request_number)}%", escape="\\"))
        if is_urgent is not None:
            stmt = stmt.where(QuoteRequest.is_urgent == is_urgent)
        if created_from is not None:
            stmt = stmt.where(QuoteRequest.created_at >= created_from)
        if created_to is not None:
            stmt = stmt.where(QuoteRequest.created_at <= created_to)

        if search:
            search_pattern = f"%{_escape_like(search)}%"
            stmt = stmt.where(
                or_(
                    QuoteRequest.request_number.ilike(search_pattern, escape="\\"),
                    QuoteRequest.name.ilike(search_pattern, escape="\\"),
                    QuoteRequest.email.ilike(search_pattern, escape="\\"),
                    QuoteRequest.phone.ilike(search_pattern, escape="\\"),
                )
            )

        result = await self.session.execute(stmt)
        return int(result.scalar_one())

    async def update_quote_request(self, request_id: int, update_data: dict) -> None:
        """Обновление данных заявки."""
        stmt = update(QuoteRequest).where(QuoteRequest.id == request_id).values(**update_data)
        await self.session.execute(stmt)

    async def delete_quote_request(self, request_id: int) -> None:
        """Удаление заявки (позиции удаляются каскадно)."""
        stmt = delete(QuoteRequest).where(QuoteRequest.id == request_id)
        await self.session.execute(stmt)

    async def has_dependencies(self, request_id: int) -> bool:
        """Проверка наличия внешних зависимостей."""
        return False


class QuoteRopeItemRepository(BaseRepository):

    def __init__(self, session: AsyncSession):
        super().__init__(session=session, model=QuoteRopeItem)

    async def add_item(self, data: QuoteRopeItemInsertDTO) -> QuoteRopeItem:
        """Добавление позиции каната."""
        return self.add(data.model_dump())

    async def get_by_id(self, item_id: int) -> QuoteRopeItem | None:
        """Получение позиции каната по ID."""
        stmt = select(QuoteRopeItem).where(QuoteRopeItem.id == item_id)
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def delete_item(self, item_id: int) -> None:
        """Удаление позиции каната."""
        stmt = delete(QuoteRopeItem).where(QuoteRopeItem.id == item_id)
        await self.session.execute(stmt)


class QuoteServiceItemRepository(BaseRepository):

    def __init__(self, session: AsyncSession):
        super().__init__(session=session, model=QuoteServiceItem)

    async def add_item(self, data: QuoteServiceItemInsertDTO) -> QuoteServiceItem:
        """Добавление позиции услуги."""
        return self.add(data.model_dump())

    async def get_by_id(self, item_id: int) -> QuoteServiceItem | None:
        """Получение позиции услуги по ID."""
        stmt = select(QuoteServiceItem).where(QuoteServiceItem.id == item_id)
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def delete_item(self, item_id: int) -> None:
        """Удаление позиции услуги."""
        stmt = delete(QuoteServiceItem).where(QuoteServiceItem.id == item_id)
        await self.session.execute(stmt)


class QuoteExtraItemRepository(BaseRepository):

    def __init__(self, session: AsyncSession):
        super().__init__(session=session, model=QuoteExtraItem)

    async def add_item(self, data: QuoteExtraItemInsertDTO) -> QuoteExtraItem:
        """Добавление позиции доп. опции."""
        return self.add(data.model_dump())

    async def get_by_id(self, item_id: int) -> QuoteExtraItem | None:
        """Получение позиции доп. опции по ID."""
        stmt = select(QuoteExtraItem).where(QuoteExtraItem.id == item_id)
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def delete_item(self, item_id: int) -> None:
        """Удаление позиции доп. опции."""
        stmt = delete(QuoteExtraItem).where(QuoteExtraItem.id == item_id)
        await self.session.execute(stmt)
