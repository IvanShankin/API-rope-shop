import enum
from datetime import datetime
from decimal import Decimal
from typing import Any, List, Optional

from pydantic import BaseModel, ConfigDict, EmailStr, Field

from src.modules.base.orm_dto import ORMDTO
from src.modules.cart.models import CartItemType
from src.modules.cart.models_dto import (
    CartItemExtraResponseDTO,
    CartItemResponseDTO,
    CartResponseDTO,
)
from src.modules.orders.models import OrderPaymentStatus, OrderStatus
from src.modules.shipping.models_dto import (
    CountryCodeStr,
    ShippingCalculateResponseDTO,
)

_CART_ITEM_TO_ORDER_RENAMES = {
    "title": "title_snapshot",
    "image_url": "image_url_snapshot",
    "color_name": "color_name_snapshot",
    "material_name": "material_name_snapshot",
    "end_a_name": "end_a_name_snapshot",
    "end_b_name": "end_b_name_snapshot",
    "details": "details_snapshot",
}


class OrderSortBy(str, enum.Enum):
    CREATED_AT = "created_at"
    UPDATED_AT = "updated_at"
    TOTAL_EUR = "total_eur"
    ORDER_NUMBER = "order_number"
    STATUS = "status"
    PAYMENT_STATUS = "payment_status"


class OrderSortOrder(str, enum.Enum):
    ASC = "asc"
    DESC = "desc"


# ==================== Входные DTO ====================


class OrderCreateRequestDTO(BaseModel):
    """
    Создание заказа из текущей корзины авторизованного пользователя.
    Если контакты или адрес не переданы явно, берутся значения по умолчанию из профиля.
    """

    shipping_country_code: Optional[CountryCodeStr] = None
    shipping_city: Optional[str] = Field(default=None, max_length=255)
    shipping_postal_code: Optional[str] = Field(default=None, max_length=50)
    shipping_street: Optional[str] = Field(default=None, max_length=500)

    customer_name: Optional[str] = Field(default=None, max_length=500)
    customer_email: Optional[EmailStr] = None
    customer_phone: Optional[str] = Field(default=None, max_length=100)
    company_name: Optional[str] = Field(default=None, max_length=1000)
    vat_id: Optional[str] = Field(default=None, max_length=50)
    comment: Optional[str] = Field(default=None, max_length=2000)

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class OrderAdminUpdateRequestDTO(BaseModel):
    """
    Обновление заказа администратором.
    Финансовые поля (shipping_eur, urgent_surcharge_eur, total_eur) защищены от
    изменения у уже оплаченного заказа (409 Conflict).
    """

    status: Optional[OrderStatus] = None
    tracking_number: Optional[str] = Field(
        default=None,
        max_length=100,
        pattern=r"^[A-Za-z0-9\-_ ]*$",
    )
    shipping_eur: Optional[Decimal] = Field(default=None, ge=0, max_digits=10, decimal_places=2)
    urgent_surcharge_eur: Optional[Decimal] = Field(default=None, ge=0, max_digits=10, decimal_places=2)
    total_eur: Optional[Decimal] = Field(default=None, ge=0, max_digits=10, decimal_places=2)

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class OrderAdminStatusUpdateRequestDTO(BaseModel):
    """Обновление статуса исполнения и (опционально) трек-номера DHL."""

    status: OrderStatus
    tracking_number: Optional[str] = Field(
        default=None,
        max_length=100,
        pattern=r"^[A-Za-z0-9\-_ ]*$",
    )

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


# ==================== Вложенные / Общие DTO ====================


class OrderItemDetailDTO(BaseModel):
    label: str
    value: str


class OrderWorkshopAddressDTO(BaseModel):
    name: Optional[str] = None
    street: Optional[str] = None
    postal_code: Optional[str] = None
    city: Optional[str] = None
    country: Optional[str] = None
    hours: Optional[str] = None


# ==================== Внутренние Insert / Update DTO ====================


class OrderInsertDTO(BaseModel):
    order_number: str
    user_id: int
    status: OrderStatus = OrderStatus.NEW
    payment_status: OrderPaymentStatus = OrderPaymentStatus.PENDING
    locale: str

    customer_account_type: str
    customer_name: str
    customer_email: str
    customer_phone: Optional[str] = None
    company_name: Optional[str] = None
    vat_id: Optional[str] = None
    company_phone: Optional[str] = None
    company_website: Optional[str] = None
    company_info: Optional[str] = None

    shipping_country_code: str
    shipping_city: str
    shipping_postal_code: str
    shipping_street: str
    comment: Optional[str] = None

    shipping_zone_code: str
    shipping_zone_name: str
    items_weight_g: int
    packaging_weight_g: int
    total_weight_g: int
    parcels_count: int
    free_shipping_applied: bool
    free_shipping_threshold_eur: Optional[Decimal] = None
    has_customer_rope: bool
    is_shipping_estimated: bool
    workshop_address_snapshot: Optional[dict[str, Any]] = None

    currency: str
    is_urgent: bool
    total_splices: int
    subtotal_eur: Decimal
    urgent_surcharge_eur: Decimal
    shipping_eur: Decimal
    total_eur: Decimal
    vat_rate: Decimal
    vat_amount_eur: Decimal
    vat_note: Optional[str] = None

    @classmethod
    def from_checkout(
        cls,
        *,
        order_number: str,
        user_id: int,
        locale: str,
        customer_account_type: str,
        customer_name: str,
        customer_email: str,
        customer_phone: Optional[str],
        company_name: Optional[str],
        vat_id: Optional[str],
        company_phone: Optional[str],
        company_website: Optional[str],
        company_info: Optional[str],
        shipping_country_code: str,
        shipping_city: str,
        shipping_postal_code: str,
        shipping_street: str,
        comment: Optional[str],
        summary: CartResponseDTO,
        shipping: ShippingCalculateResponseDTO,
        subtotal_eur: Decimal,
        urgent_surcharge_eur: Decimal,
        shipping_eur: Decimal,
        total_eur: Decimal,
        vat_rate: Decimal,
        vat_amount_eur: Decimal,
        workshop_snapshot: Optional[OrderWorkshopAddressDTO],
    ) -> "OrderInsertDTO":
        return cls(
            order_number=order_number,
            user_id=user_id,
            locale=locale,
            customer_account_type=customer_account_type,
            customer_name=customer_name,
            customer_email=customer_email,
            customer_phone=customer_phone,
            company_name=company_name,
            vat_id=vat_id,
            company_phone=company_phone,
            company_website=company_website,
            company_info=company_info,
            shipping_country_code=shipping_country_code,
            shipping_city=shipping_city,
            shipping_postal_code=shipping_postal_code,
            shipping_street=shipping_street,
            comment=comment,
            shipping_zone_code=shipping.zone_code,
            shipping_zone_name=shipping.zone_name,
            items_weight_g=shipping.items_weight_g,
            packaging_weight_g=shipping.packaging_weight_g,
            total_weight_g=shipping.total_weight_g,
            parcels_count=shipping.parcels_count,
            free_shipping_applied=shipping.free_shipping_applied,
            free_shipping_threshold_eur=shipping.free_shipping_threshold_eur,
            has_customer_rope=summary.has_customer_rope,
            is_shipping_estimated=summary.is_shipping_estimated,
            workshop_address_snapshot=workshop_snapshot.model_dump() if workshop_snapshot else None,
            currency=summary.currency,
            is_urgent=summary.is_urgent,
            total_splices=summary.total_splices,
            subtotal_eur=subtotal_eur,
            urgent_surcharge_eur=urgent_surcharge_eur,
            shipping_eur=shipping_eur,
            total_eur=total_eur,
            vat_rate=vat_rate,
            vat_amount_eur=vat_amount_eur,
            vat_note=summary.vat_note,
        )


class OrderItemInsertDTO(BaseModel):
    order_id: int
    item_type: CartItemType
    title_snapshot: str
    image_url_snapshot: Optional[str] = None
    quantity: int

    product_id: Optional[int] = None
    variant_id: Optional[int] = None
    color_id: Optional[int] = None
    end_a_type_id: Optional[int] = None
    end_b_type_id: Optional[int] = None
    splice_type_id: Optional[int] = None
    splice_material_id: Optional[int] = None

    color_name_snapshot: Optional[str] = None
    material_name_snapshot: Optional[str] = None
    diameter_mm: Optional[Decimal] = None
    length_m: Optional[Decimal] = None
    allowance_m: Optional[Decimal] = None
    effective_length_m: Optional[Decimal] = None
    end_a_name_snapshot: Optional[str] = None
    end_a_eye_size_cm: Optional[Decimal] = None
    end_a_cost_eur: Decimal = Decimal("0.00")
    end_b_name_snapshot: Optional[str] = None
    end_b_eye_size_cm: Optional[Decimal] = None
    end_b_cost_eur: Decimal = Decimal("0.00")
    eye_size_cm: Optional[Decimal] = None
    price_unit: Optional[str] = None
    splices_count: int = 0
    is_customer_rope: bool = False

    base_cost_eur: Decimal
    extras_cost_eur: Decimal = Decimal("0.00")
    unit_price_eur: Decimal
    total_eur: Decimal
    weight_g: int = 0
    details_snapshot: List[dict[str, str]] = Field(default_factory=list)

    @classmethod
    def from_cart_item(cls, order_id: int, item: CartItemResponseDTO) -> "OrderItemInsertDTO":
        payload = item.model_dump(
            exclude={"id", "is_available", "unavailable_reason", "weight_missing", "extras"}
        )
        for src_key, dst_key in _CART_ITEM_TO_ORDER_RENAMES.items():
            payload[dst_key] = payload.pop(src_key)
        return cls(order_id=order_id, **payload)


class OrderItemExtraInsertDTO(BaseModel):
    order_item_id: int
    extra_id: Optional[int] = None
    code_snapshot: str
    name_snapshot: str
    billing_type_snapshot: str
    quantity: int
    unit_price_eur: Decimal
    total_eur: Decimal
    deduplicated: bool = False

    @classmethod
    def from_cart_extra(cls, order_item_id: int, extra: CartItemExtraResponseDTO) -> "OrderItemExtraInsertDTO":
        payload = extra.model_dump()
        payload["code_snapshot"] = payload.pop("code")
        payload["name_snapshot"] = payload.pop("name")
        payload["billing_type_snapshot"] = payload.pop("billing_type")
        return cls(order_item_id=order_item_id, **payload)


class OrderUpdateDTO(BaseModel):
    status: Optional[OrderStatus] = None
    payment_status: Optional[OrderPaymentStatus] = None
    tracking_number: Optional[str] = None
    shipped_at: Optional[datetime] = None
    shipping_eur: Optional[Decimal] = None
    urgent_surcharge_eur: Optional[Decimal] = None
    total_eur: Optional[Decimal] = None
    vat_amount_eur: Optional[Decimal] = None
    payment_provider: Optional[str] = None
    payment_session_id: Optional[str] = None
    payment_transaction_id: Optional[str] = None
    paid_at: Optional[datetime] = None


# ==================== Выходные DTO ====================


class OrderItemExtraResponseDTO(ORMDTO):
    id: int
    extra_id: Optional[int] = None
    code_snapshot: str
    name_snapshot: str
    billing_type_snapshot: str
    quantity: int
    unit_price_eur: Decimal
    total_eur: Decimal
    deduplicated: bool = False


class OrderItemResponseDTO(ORMDTO):
    id: int
    item_type: CartItemType
    title_snapshot: str
    image_url_snapshot: Optional[str] = None
    quantity: int

    product_id: Optional[int] = None
    variant_id: Optional[int] = None
    color_id: Optional[int] = None
    color_name_snapshot: Optional[str] = None
    material_name_snapshot: Optional[str] = None
    diameter_mm: Optional[Decimal] = None
    length_m: Optional[Decimal] = None
    allowance_m: Optional[Decimal] = None
    effective_length_m: Optional[Decimal] = None
    end_a_type_id: Optional[int] = None
    end_a_name_snapshot: Optional[str] = None
    end_a_eye_size_cm: Optional[Decimal] = None
    end_a_cost_eur: Decimal
    end_b_type_id: Optional[int] = None
    end_b_name_snapshot: Optional[str] = None
    end_b_eye_size_cm: Optional[Decimal] = None
    end_b_cost_eur: Decimal
    splice_type_id: Optional[int] = None
    splice_material_id: Optional[int] = None
    eye_size_cm: Optional[Decimal] = None
    price_unit: Optional[str] = None
    splices_count: int
    is_customer_rope: bool

    base_cost_eur: Decimal
    extras_cost_eur: Decimal
    unit_price_eur: Decimal
    total_eur: Decimal
    weight_g: int
    details_snapshot: List[OrderItemDetailDTO] = Field(default_factory=list)
    extras: List[OrderItemExtraResponseDTO] = Field(default_factory=list)


class OrderResponseDTO(ORMDTO):
    id: int
    order_number: str
    user_id: Optional[int] = None
    status: OrderStatus
    payment_status: OrderPaymentStatus
    locale: str

    customer_account_type: str
    customer_name: str
    customer_email: str
    customer_phone: Optional[str] = None
    company_name: Optional[str] = None
    vat_id: Optional[str] = None
    company_phone: Optional[str] = None
    company_website: Optional[str] = None
    company_info: Optional[str] = None

    shipping_country_code: str
    shipping_city: str
    shipping_postal_code: str
    shipping_street: str
    comment: Optional[str] = None

    shipping_zone_code: str
    shipping_zone_name: str
    items_weight_g: int
    packaging_weight_g: int
    total_weight_g: int
    parcels_count: int
    free_shipping_applied: bool
    free_shipping_threshold_eur: Optional[Decimal] = None
    has_customer_rope: bool
    is_shipping_estimated: bool
    workshop_address_snapshot: Optional[OrderWorkshopAddressDTO] = None

    currency: str
    is_urgent: bool
    total_splices: int
    subtotal_eur: Decimal
    urgent_surcharge_eur: Decimal
    shipping_eur: Decimal
    total_eur: Decimal
    vat_rate: Decimal
    vat_amount_eur: Decimal
    vat_note: Optional[str] = None

    payment_provider: Optional[str] = None
    payment_session_id: Optional[str] = None
    payment_transaction_id: Optional[str] = None
    paid_at: Optional[datetime] = None
    can_pay_online: bool = False

    tracking_number: Optional[str] = None
    tracking_url: Optional[str] = None
    shipped_at: Optional[datetime] = None

    created_at: datetime
    updated_at: datetime
    items: List[OrderItemResponseDTO] = Field(default_factory=list)


class OrderSummaryResponseDTO(ORMDTO):
    """Компактная карточка заказа для списка в личном кабинете и таблице админки."""

    id: int
    order_number: str
    status: OrderStatus
    payment_status: OrderPaymentStatus
    locale: str
    customer_account_type: str
    customer_name: str
    customer_email: str
    company_name: Optional[str] = None
    vat_id: Optional[str] = None
    shipping_country_code: str
    is_urgent: bool
    has_customer_rope: bool
    items_count: int
    total_quantity: int
    currency: str
    total_eur: Decimal
    shipping_eur: Decimal
    total_weight_g: int
    payment_provider: Optional[str] = None
    payment_transaction_id: Optional[str] = None
    paid_at: Optional[datetime] = None
    can_pay_online: bool = False
    tracking_number: Optional[str] = None
    tracking_url: Optional[str] = None
    shipped_at: Optional[datetime] = None
    created_at: datetime
    updated_at: datetime


class OrderListResponseDTO(BaseModel):
    items: List[OrderSummaryResponseDTO] = Field(default_factory=list)
    total: int
    skip: int
    limit: int
