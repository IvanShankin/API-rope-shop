from datetime import datetime, UTC
from decimal import Decimal, ROUND_HALF_UP
from typing import Optional, Tuple

from sqlalchemy.ext.asyncio import AsyncSession

from src.modules.base.database_model import DEFAULT_LOCALE, Language
from src.modules.base.exception import NoDataForUpdate, ServiceException
from src.modules.cart.models_dto import CartPatchDTO
from src.modules.cart.pricing_service import CartPricingService
from src.modules.cart.repository import CartItemRepository, CartRepository
from src.modules.orders.exception import (
    OrderNotFound,
    OrderPaidModificationForbidden,
    OrderPaymentConflict,
    OrderValidationError,
)
from src.modules.orders.models import Order, OrderPaymentStatus, OrderStatus
from src.modules.orders.models_dto import (
    OrderAdminStatusUpdateRequestDTO,
    OrderAdminUpdateRequestDTO,
    OrderCreateRequestDTO,
    OrderInsertDTO,
    OrderItemExtraInsertDTO,
    OrderItemInsertDTO,
    OrderListResponseDTO,
    OrderResponseDTO,
    OrderSortBy,
    OrderSortOrder,
    OrderSummaryResponseDTO,
    OrderUpdateDTO,
    OrderWorkshopAddressDTO,
)
from src.modules.orders.repository import OrderRepository
from src.modules.settings.service import SettingsService
from src.modules.shipping.constants import EU_COUNTRY_CODES
from src.modules.users.models_dto import UserDTO

_CENT = Decimal("0.01")
_FINANCIAL_FIELDS = frozenset({"shipping_eur", "urgent_surcharge_eur", "total_eur"})


def _q2(value: Decimal) -> Decimal:
    return value.quantize(_CENT, rounding=ROUND_HALF_UP)


def _extract_vat_amount(total_brutto: Decimal, vat_rate: Decimal) -> Decimal:
    if vat_rate <= 0 or total_brutto <= 0:
        return Decimal("0.00")
    divisor = Decimal("1.00") + (vat_rate / Decimal("100"))
    return _q2(total_brutto - (total_brutto / divisor))


def _resolve_order_locale(user: UserDTO, explicit_locale: Optional[Language]) -> Language:
    if explicit_locale is not None:
        return explicit_locale
    if user.preferred_language:
        try:
            return Language(user.preferred_language)
        except ValueError:
            pass
    return DEFAULT_LOCALE


class OrderService:

    def __init__(
        self,
        order_repo: OrderRepository,
        cart_repo: CartRepository,
        cart_item_repo: CartItemRepository,
        pricing_service: CartPricingService,
        settings_service: SettingsService,
        session_db: AsyncSession,
    ):
        self.order_repo = order_repo
        self.cart_repo = cart_repo
        self.cart_item_repo = cart_item_repo
        self.pricing_service = pricing_service
        self.settings_service = settings_service
        self.session_db = session_db

    @staticmethod
    def _to_response_dto(order: Order, *, is_admin: bool = False) -> OrderResponseDTO:
        dto = OrderResponseDTO.model_validate(order)
        # По ТЗ §4 адрес мастерской для давальческого каната показывается клиенту только после оплаты
        if not is_admin and order.payment_status != OrderPaymentStatus.PAID:
            dto = dto.model_copy(update={"workshop_address_snapshot": None})
        return dto

    async def _build_workshop_snapshot(self) -> Optional[OrderWorkshopAddressDTO]:
        settings = await self.settings_service.get_settings()
        snapshot = OrderWorkshopAddressDTO(
            name=settings.workshop_name,
            street=settings.workshop_street,
            postal_code=settings.workshop_postal_code,
            city=settings.workshop_city,
            country=settings.workshop_country,
            hours=settings.workshop_hours,
        )
        return snapshot if any(snapshot.model_dump().values()) else None

    # ==================== Клиентские методы ====================

    async def create_order_from_cart(
        self,
        user: UserDTO,
        data: OrderCreateRequestDTO,
        locale: Optional[Language] = None,
    ) -> OrderResponseDTO:
        """
        Оформляет заказ из текущей корзины пользователя в одной транзакции:
        пересчитывает цены/вес/доставку на сервере, сохраняет неизменяемые снапшоты и очищает корзину.
        """
        country_code = data.shipping_country_code or (
            user.default_country_code.strip().upper() if user.default_country_code else None
        )
        if not country_code or country_code not in EU_COUNTRY_CODES:
            raise OrderValidationError("A supported EU shipping country code is required.")

        shipping_city = data.shipping_city or (user.default_city.strip() if user.default_city else None)
        shipping_postal_code = data.shipping_postal_code or (
            user.default_postal_code.strip() if user.default_postal_code else None
        )
        shipping_street = data.shipping_street or (user.default_street.strip() if user.default_street else None)
        if not shipping_city or not shipping_postal_code or not shipping_street:
            raise OrderValidationError(
                "Complete shipping address (city, postal code, street) is required."
            )

        company_name = (data.company_name or None) if data.company_name is not None else user.company_name
        vat_id = (data.vat_id or None) if data.vat_id is not None else user.vat_id
        customer_name = data.customer_name or user.full_name or company_name or user.email
        customer_email = str(data.customer_email or user.email).strip().lower()
        customer_phone = (data.customer_phone or None) if data.customer_phone is not None else (
            user.phone or user.company_phone
        )

        effective_locale = _resolve_order_locale(user, locale)

        cart = await self.cart_repo.get_by_user_id(user.id, include_items=True)
        if cart is None or not cart.items:
            raise OrderValidationError("Cart is empty.")

        summary = await self.pricing_service.build_cart_response(
            cart=cart,
            locale=effective_locale,
            is_guest=False,
            country_code=country_code,
        )
        if summary.has_unavailable_items:
            raise OrderValidationError(
                "Cart contains unavailable items. Please remove or update them before checkout."
            )
        if summary.shipping_preview is None:
            raise OrderValidationError("Shipping could not be calculated for the selected country.")
        if (
            summary.is_urgent
            and summary.urgent_max_splices is not None
            and summary.total_splices > summary.urgent_max_splices
        ):
            raise OrderValidationError(
                f"Urgent processing exceeds maximum allowed splices ({summary.urgent_max_splices})."
            )

        shipping = summary.shipping_preview
        subtotal_eur = _q2(summary.subtotal_eur)
        urgent_surcharge_eur = _q2(summary.urgent_surcharge_eur)
        shipping_eur = _q2(shipping.shipping_eur)
        total_eur = _q2(subtotal_eur + urgent_surcharge_eur + shipping_eur)
        vat_rate = _q2(summary.vat_rate)
        vat_amount_eur = _extract_vat_amount(total_eur, vat_rate)

        workshop_snapshot = (
            await self._build_workshop_snapshot() if summary.has_customer_rope else None
        )

        try:
            seq = await self.order_repo.get_next_order_number_seq()
            order_number = f"RPL-{datetime.now(UTC).year}-{seq:04d}"

            order_dto = OrderInsertDTO.from_checkout(
                order_number=order_number,
                user_id=user.id,
                locale=effective_locale.value,
                customer_account_type=user.account_type.value,
                customer_name=customer_name,
                customer_email=customer_email,
                customer_phone=customer_phone,
                company_name=company_name,
                vat_id=vat_id,
                company_phone=user.company_phone,
                company_website=user.company_website,
                company_info=user.company_info,
                shipping_country_code=country_code,
                shipping_city=shipping_city,
                shipping_postal_code=shipping_postal_code,
                shipping_street=shipping_street,
                comment=data.comment or None,
                summary=summary,
                shipping=shipping,
                subtotal_eur=subtotal_eur,
                urgent_surcharge_eur=urgent_surcharge_eur,
                shipping_eur=shipping_eur,
                total_eur=total_eur,
                vat_rate=vat_rate,
                vat_amount_eur=vat_amount_eur,
                workshop_snapshot=workshop_snapshot,
            )
            order = self.order_repo.create_order(order_dto)
            await self.session_db.flush()

            for item in summary.items:
                order_item = self.order_repo.create_order_item(
                    OrderItemInsertDTO.from_cart_item(order.id, item)
                )
                await self.session_db.flush()
                for extra in item.extras:
                    self.order_repo.create_order_item_extra(
                        OrderItemExtraInsertDTO.from_cart_extra(order_item.id, extra)
                    )

            await self.cart_item_repo.delete_by_cart_id(cart.id)
            await self.cart_repo.update_cart(cart.id, CartPatchDTO(is_urgent=False))
            await self.session_db.commit()
        except (OrderValidationError, OrderPaidModificationForbidden):
            await self.session_db.rollback()
            raise
        except Exception as exc:
            await self.session_db.rollback()
            raise ServiceException(str(exc)) from exc

        created = await self.order_repo.get_by_id_with_items(order.id)
        if created is None:
            raise OrderNotFound(f"Order #{order.id} not found after creation")
        return self._to_response_dto(created, is_admin=False)

    async def get_my_orders(
        self,
        user: UserDTO,
        *,
        status: Optional[OrderStatus] = None,
        payment_status: Optional[OrderPaymentStatus] = None,
        skip: int = 0,
        limit: int = 20,
    ) -> OrderListResponseDTO:
        orders, total = await self.order_repo.list_orders(
            user_id=user.id,
            status=status,
            payment_status=payment_status,
            sort_by="created_at",
            sort_order="desc",
            skip=skip,
            limit=limit,
        )
        return OrderListResponseDTO(
            items=[OrderSummaryResponseDTO.model_validate(o) for o in orders],
            total=total,
            skip=skip,
            limit=limit,
        )

    async def get_my_order(self, user: UserDTO, order_id: int) -> OrderResponseDTO:
        order = await self.order_repo.get_by_id_and_user(order_id=order_id, user_id=user.id)
        if order is None:
            raise OrderNotFound(f"Order #{order_id} not found")
        return self._to_response_dto(order, is_admin=False)

    # ==================== Админские методы ====================

    async def list_orders_admin(
        self,
        *,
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
        sort_by: OrderSortBy = OrderSortBy.CREATED_AT,
        sort_order: OrderSortOrder = OrderSortOrder.DESC,
        skip: int = 0,
        limit: int = 50,
    ) -> OrderListResponseDTO:
        orders, total = await self.order_repo.list_orders(
            status=status,
            payment_status=payment_status,
            customer_account_type=customer_account_type,
            is_urgent=is_urgent,
            has_customer_rope=has_customer_rope,
            order_number=order_number,
            email=email,
            created_from=created_from,
            created_to=created_to,
            search=search,
            sort_by=sort_by.value,
            sort_order=sort_order.value,
            skip=skip,
            limit=limit,
        )
        return OrderListResponseDTO(
            items=[OrderSummaryResponseDTO.model_validate(o) for o in orders],
            total=total,
            skip=skip,
            limit=limit,
        )

    async def get_order_admin(self, order_id: int) -> OrderResponseDTO:
        order = await self.order_repo.get_by_id_with_items(order_id)
        if order is None:
            raise OrderNotFound(f"Order #{order_id} not found")
        return self._to_response_dto(order, is_admin=True)

    async def update_order_admin(
        self,
        order_id: int,
        data: OrderAdminUpdateRequestDTO,
    ) -> Tuple[OrderResponseDTO, bool]:
        """
        Обновляет заказ администратором. Возвращает (OrderResponseDTO, status_changed).
        Финансовые поля оплаченного заказа защищены (409 Conflict).
        """
        if not data.model_fields_set:
            raise NoDataForUpdate()

        order = await self.order_repo.get_by_id_with_items(order_id)
        if order is None:
            raise OrderNotFound(f"Order #{order_id} not found")

        financial_touched = bool(data.model_fields_set & _FINANCIAL_FIELDS)
        if order.payment_status == OrderPaymentStatus.PAID and financial_touched:
            raise OrderPaidModificationForbidden(
                "Financial amounts of a paid order cannot be modified."
            )

        update_fields: dict = {}
        status_changed = False

        if "status" in data.model_fields_set and data.status is not None:
            status_changed = data.status != order.status
            update_fields["status"] = data.status
            if data.status == OrderStatus.SHIPPED and order.shipped_at is None:
                update_fields["shipped_at"] = datetime.now(UTC)

        if "tracking_number" in data.model_fields_set:
            update_fields["tracking_number"] = data.tracking_number or None

        if financial_touched:
            new_shipping = (
                _q2(data.shipping_eur)
                if "shipping_eur" in data.model_fields_set and data.shipping_eur is not None
                else _q2(Decimal(str(order.shipping_eur)))
            )
            new_urgent = (
                _q2(data.urgent_surcharge_eur)
                if "urgent_surcharge_eur" in data.model_fields_set and data.urgent_surcharge_eur is not None
                else _q2(Decimal(str(order.urgent_surcharge_eur)))
            )
            expected_total = _q2(Decimal(str(order.subtotal_eur)) + new_urgent + new_shipping)
            if "total_eur" in data.model_fields_set and data.total_eur is not None:
                if _q2(data.total_eur) != expected_total:
                    raise OrderValidationError(
                        f"total_eur ({_q2(data.total_eur)}) must equal subtotal + urgent surcharge + shipping ({expected_total})."
                    )
            update_fields.update(
                shipping_eur=new_shipping,
                urgent_surcharge_eur=new_urgent,
                total_eur=expected_total,
                vat_amount_eur=_extract_vat_amount(expected_total, Decimal(str(order.vat_rate))),
            )

        if update_fields:
            try:
                await self.order_repo.update_order(order.id, OrderUpdateDTO(**update_fields))
                await self.session_db.commit()
            except Exception as exc:
                await self.session_db.rollback()
                raise ServiceException(str(exc)) from exc

        refreshed = await self.order_repo.get_by_id_with_items(order.id)
        if refreshed is None:
            raise OrderNotFound(f"Order #{order.id} not found")
        return self._to_response_dto(refreshed, is_admin=True), status_changed

    async def update_order_status_admin(
        self,
        order_id: int,
        data: OrderAdminStatusUpdateRequestDTO,
    ) -> Tuple[OrderResponseDTO, bool]:
        payload = OrderAdminUpdateRequestDTO.model_validate(data.model_dump(exclude_unset=True))
        return await self.update_order_admin(order_id=order_id, data=payload)

    # ==================== Внутренние методы для модуля payments ====================

    async def attach_payment_session(
        self,
        order_id: int,
        *,
        provider: str,
        session_id: str,
    ) -> OrderResponseDTO:
        order = await self.order_repo.get_by_id_with_items(order_id)
        if order is None:
            raise OrderNotFound(f"Order #{order_id} not found")
        if order.payment_status == OrderPaymentStatus.PAID:
            raise OrderPaymentConflict("Order is already paid.")

        try:
            await self.order_repo.update_order(
                order.id,
                OrderUpdateDTO(payment_provider=provider, payment_session_id=session_id),
            )
            await self.session_db.commit()
        except Exception as exc:
            await self.session_db.rollback()
            raise ServiceException(str(exc)) from exc

        refreshed = await self.order_repo.get_by_id_with_items(order.id)
        if refreshed is None:
            raise OrderNotFound(f"Order #{order.id} not found")
        return self._to_response_dto(refreshed, is_admin=True)

    async def mark_order_paid(
        self,
        order_id: int,
        *,
        provider: str,
        transaction_id: str,
        session_id: Optional[str] = None,
    ) -> Tuple[OrderResponseDTO, bool]:
        """
        Идемпотентная фиксация подтверждённой оплаты от webhook платёжного провайдера.
        Возвращает (OrderResponseDTO, newly_paid).
        """
        order = await self.order_repo.get_by_id_with_items(order_id)
        if order is None:
            raise OrderNotFound(f"Order #{order_id} not found")

        if order.payment_status == OrderPaymentStatus.PAID:
            if order.payment_transaction_id == transaction_id:
                return self._to_response_dto(order, is_admin=True), False
            raise OrderPaymentConflict(
                f"Order #{order.order_number} is already paid with a different transaction."
            )

        patch = OrderUpdateDTO(
            payment_status=OrderPaymentStatus.PAID,
            payment_provider=provider,
            payment_transaction_id=transaction_id,
            paid_at=datetime.now(UTC),
            **({"payment_session_id": session_id} if session_id is not None else {}),
        )
        try:
            await self.order_repo.update_order(order.id, patch)
            await self.session_db.commit()
        except Exception as exc:
            await self.session_db.rollback()
            raise ServiceException(str(exc)) from exc

        refreshed = await self.order_repo.get_by_id_with_items(order.id)
        if refreshed is None:
            raise OrderNotFound(f"Order #{order.id} not found")
        return self._to_response_dto(refreshed, is_admin=True), True
