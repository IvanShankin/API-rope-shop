import enum
from datetime import datetime
from decimal import Decimal
from typing import TYPE_CHECKING, Any, List, Optional
from urllib.parse import quote

from sqlalchemy import (
    JSON,
    Boolean,
    CheckConstraint,
    DateTime,
    Enum,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    Sequence,
    String,
    Text,
    func,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from src.core.database.database import Base
from src.modules.cart.models import CartItemType

order_number_seq = Sequence("order_number_seq", metadata=Base.metadata)

if TYPE_CHECKING:
    from src.modules.colors.models import Color
    from src.modules.configurator_extra.models import ConfiguratorExtra
    from src.modules.products.models import Product, ProductVariant
    from src.modules.splice_materials.models import SpliceMaterial
    from src.modules.splice_types.models import SpliceType
    from src.modules.users.models import User


class OrderStatus(str, enum.Enum):
    NEW = "new"
    IN_PROGRESS = "in_progress"
    CONFIRMED = "confirmed"
    SHIPPED = "shipped"
    COMPLETED = "completed"
    CANCELLED = "cancelled"


class OrderPaymentStatus(str, enum.Enum):
    PENDING = "pending"
    PAID = "paid"
    FAILED = "failed"
    CANCELLED = "cancelled"
    REFUNDED = "refunded"


_PAYABLE_PAYMENT_STATUSES = frozenset(
    {OrderPaymentStatus.PENDING, OrderPaymentStatus.FAILED, OrderPaymentStatus.CANCELLED}
)


def build_dhl_tracking_url(tracking_number: Optional[str]) -> Optional[str]:
    if not tracking_number or not tracking_number.strip():
        return None
    encoded = quote(tracking_number.strip(), safe="")
    return f"https://www.dhl.de/de/privatkunden/pakete-empfangen/verfolgen.html?piececode={encoded}"


class Order(Base):
    """
    Заказ интернет-магазина (100% предоплата).
    Хранит неизменяемые снапшоты клиента (B2C/B2B), адреса, позиций, веса,
    тарифа доставки DHL, MwSt. и адреса мастерской на момент оформления.
    """

    __tablename__ = "orders"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    order_number: Mapped[str] = mapped_column(String(50), nullable=False, unique=True, index=True)
    user_id: Mapped[Optional[int]] = mapped_column(
        Integer,
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )

    status: Mapped[OrderStatus] = mapped_column(
        Enum(
            OrderStatus,
            values_callable=lambda x: [e.value for e in x],
            name="order_status",
            native_enum=False,
            length=30,
        ),
        nullable=False,
        default=OrderStatus.NEW,
        server_default=OrderStatus.NEW.value,
        index=True,
    )
    payment_status: Mapped[OrderPaymentStatus] = mapped_column(
        Enum(
            OrderPaymentStatus,
            values_callable=lambda x: [e.value for e in x],
            name="order_payment_status",
            native_enum=False,
            length=30,
        ),
        nullable=False,
        default=OrderPaymentStatus.PENDING,
        server_default=OrderPaymentStatus.PENDING.value,
        index=True,
    )
    locale: Mapped[str] = mapped_column(String(10), nullable=False, default="ger", server_default="ger")

    # Снапшот клиента и B2B-реквизитов
    customer_account_type: Mapped[str] = mapped_column(
        String(20), nullable=False, default="b2c", server_default="b2c"
    )
    customer_name: Mapped[str] = mapped_column(String(500), nullable=False)
    customer_email: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    customer_phone: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    company_name: Mapped[Optional[str]] = mapped_column(String(1000), nullable=True)
    vat_id: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    company_phone: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    company_website: Mapped[Optional[str]] = mapped_column(String(1000), nullable=True)
    company_info: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    # Снапшот адреса доставки
    shipping_country_code: Mapped[str] = mapped_column(String(2), nullable=False)
    shipping_city: Mapped[str] = mapped_column(String(255), nullable=False)
    shipping_postal_code: Mapped[str] = mapped_column(String(50), nullable=False)
    shipping_street: Mapped[str] = mapped_column(String(500), nullable=False)
    comment: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    # Снапшот расчёта доставки DHL
    shipping_zone_code: Mapped[str] = mapped_column(String(50), nullable=False)
    shipping_zone_name: Mapped[str] = mapped_column(String(255), nullable=False)
    items_weight_g: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default="0")
    packaging_weight_g: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default="0")
    total_weight_g: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default="0")
    parcels_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default="0")
    free_shipping_applied: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default=text("false")
    )
    free_shipping_threshold_eur: Mapped[Optional[Decimal]] = mapped_column(Numeric(10, 2), nullable=True)
    has_customer_rope: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default=text("false")
    )
    is_shipping_estimated: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default=text("false")
    )
    workshop_address_snapshot: Mapped[Optional[dict[str, Any]]] = mapped_column(JSON, nullable=True)

    # Финансовый снапшот (защищён от изменений после оплаты)
    currency: Mapped[str] = mapped_column(String(10), nullable=False, default="EUR", server_default="EUR")
    is_urgent: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default=text("false")
    )
    total_splices: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default="0")
    subtotal_eur: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)
    urgent_surcharge_eur: Mapped[Decimal] = mapped_column(
        Numeric(10, 2), nullable=False, default=Decimal("0.00"), server_default="0"
    )
    shipping_eur: Mapped[Decimal] = mapped_column(
        Numeric(10, 2), nullable=False, default=Decimal("0.00"), server_default="0"
    )
    total_eur: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)
    vat_rate: Mapped[Decimal] = mapped_column(
        Numeric(5, 2), nullable=False, default=Decimal("0.00"), server_default="0"
    )
    vat_amount_eur: Mapped[Decimal] = mapped_column(
        Numeric(10, 2), nullable=False, default=Decimal("0.00"), server_default="0"
    )
    vat_note: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)

    # Платёжные данные (заполняются модулем payments / webhook)
    payment_provider: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    payment_session_id: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    payment_transaction_id: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    paid_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

    # Трекинг DHL
    tracking_number: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    shipped_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False, index=True
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )

    user: Mapped[Optional["User"]] = relationship("User")
    items: Mapped[List["OrderItem"]] = relationship(
        "OrderItem",
        back_populates="order",
        cascade="all, delete-orphan",
        order_by="OrderItem.id",
    )

    @property
    def items_count(self) -> int:
        if "items" not in self.__dict__ or not self.items:
            return 0
        return len(self.items)

    @property
    def total_quantity(self) -> int:
        if "items" not in self.__dict__ or not self.items:
            return 0
        return sum(item.quantity for item in self.items)

    @property
    def can_pay_online(self) -> bool:
        return self.payment_status in _PAYABLE_PAYMENT_STATUSES and self.status != OrderStatus.CANCELLED

    @property
    def tracking_url(self) -> Optional[str]:
        return build_dhl_tracking_url(self.tracking_number)

    __table_args__ = (
        CheckConstraint("subtotal_eur >= 0", name="ck_orders_subtotal_non_negative"),
        CheckConstraint("urgent_surcharge_eur >= 0", name="ck_orders_urgent_surcharge_non_negative"),
        CheckConstraint("shipping_eur >= 0", name="ck_orders_shipping_non_negative"),
        CheckConstraint("total_eur >= 0", name="ck_orders_total_non_negative"),
        CheckConstraint("items_weight_g >= 0", name="ck_orders_items_weight_non_negative"),
        CheckConstraint("packaging_weight_g >= 0", name="ck_orders_packaging_weight_non_negative"),
        CheckConstraint("total_weight_g >= 0", name="ck_orders_total_weight_non_negative"),
        CheckConstraint("parcels_count >= 0", name="ck_orders_parcels_count_non_negative"),
        Index(
            "uq_orders_payment_session_id_not_null",
            "payment_session_id",
            unique=True,
            postgresql_where=text("payment_session_id IS NOT NULL"),
        ),
        Index(
            "uq_orders_payment_transaction_id_not_null",
            "payment_transaction_id",
            unique=True,
            postgresql_where=text("payment_transaction_id IS NOT NULL"),
        ),
    )


class OrderItem(Base):
    """Снапшот отдельной позиции заказа (товар каталога, канат с заделками или услуга)."""

    __tablename__ = "order_items"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    order_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("orders.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    item_type: Mapped[CartItemType] = mapped_column(
        Enum(
            CartItemType,
            values_callable=lambda x: [e.value for e in x],
            name="order_item_type",
            native_enum=False,
            length=30,
        ),
        nullable=False,
    )
    title_snapshot: Mapped[str] = mapped_column(String(500), nullable=False)
    image_url_snapshot: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    quantity: Mapped[int] = mapped_column(Integer, nullable=False, default=1)

    # Ссылки на исходные сущности (SET NULL для сохранения истории заказов)
    product_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("products.id", ondelete="SET NULL"), nullable=True, index=True
    )
    variant_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("product_variants.id", ondelete="SET NULL"), nullable=True, index=True
    )
    color_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("colors.id", ondelete="SET NULL"), nullable=True, index=True
    )
    end_a_type_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("splice_types.id", ondelete="SET NULL"), nullable=True, index=True
    )
    end_b_type_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("splice_types.id", ondelete="SET NULL"), nullable=True, index=True
    )
    splice_type_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("splice_types.id", ondelete="SET NULL"), nullable=True, index=True
    )
    splice_material_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("splice_materials.id", ondelete="SET NULL"), nullable=True, index=True
    )

    # Снапшот конфигурации
    color_name_snapshot: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    material_name_snapshot: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    diameter_mm: Mapped[Optional[Decimal]] = mapped_column(Numeric(6, 2), nullable=True)
    length_m: Mapped[Optional[Decimal]] = mapped_column(Numeric(8, 2), nullable=True)
    allowance_m: Mapped[Optional[Decimal]] = mapped_column(Numeric(6, 2), nullable=True)
    effective_length_m: Mapped[Optional[Decimal]] = mapped_column(Numeric(8, 2), nullable=True)
    end_a_name_snapshot: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    end_a_eye_size_cm: Mapped[Optional[Decimal]] = mapped_column(Numeric(6, 2), nullable=True)
    end_a_cost_eur: Mapped[Decimal] = mapped_column(
        Numeric(10, 2), nullable=False, default=Decimal("0.00"), server_default="0"
    )
    end_b_name_snapshot: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    end_b_eye_size_cm: Mapped[Optional[Decimal]] = mapped_column(Numeric(6, 2), nullable=True)
    end_b_cost_eur: Mapped[Decimal] = mapped_column(
        Numeric(10, 2), nullable=False, default=Decimal("0.00"), server_default="0"
    )
    eye_size_cm: Mapped[Optional[Decimal]] = mapped_column(Numeric(6, 2), nullable=True)
    price_unit: Mapped[Optional[str]] = mapped_column(String(20), nullable=True)
    splices_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default="0")
    is_customer_rope: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default=text("false")
    )

    # Снапшот цен и веса
    base_cost_eur: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)
    extras_cost_eur: Mapped[Decimal] = mapped_column(
        Numeric(10, 2), nullable=False, default=Decimal("0.00"), server_default="0"
    )
    unit_price_eur: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)
    total_eur: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)
    weight_g: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default="0")
    details_snapshot: Mapped[List[dict[str, str]]] = mapped_column(JSON, nullable=False, default=list)

    order: Mapped["Order"] = relationship("Order", back_populates="items")
    product: Mapped[Optional["Product"]] = relationship("Product")
    variant: Mapped[Optional["ProductVariant"]] = relationship("ProductVariant")
    color: Mapped[Optional["Color"]] = relationship("Color")
    extras: Mapped[List["OrderItemExtra"]] = relationship(
        "OrderItemExtra",
        back_populates="order_item",
        cascade="all, delete-orphan",
        order_by="OrderItemExtra.id",
    )

    __table_args__ = (
        CheckConstraint("quantity >= 1 AND quantity <= 10000", name="ck_order_items_quantity_range"),
        CheckConstraint("base_cost_eur >= 0", name="ck_order_items_base_cost_non_negative"),
        CheckConstraint("extras_cost_eur >= 0", name="ck_order_items_extras_cost_non_negative"),
        CheckConstraint("end_a_cost_eur >= 0", name="ck_order_items_end_a_cost_non_negative"),
        CheckConstraint("end_b_cost_eur >= 0", name="ck_order_items_end_b_cost_non_negative"),
        CheckConstraint("unit_price_eur >= 0", name="ck_order_items_unit_price_non_negative"),
        CheckConstraint("total_eur >= 0", name="ck_order_items_total_non_negative"),
        CheckConstraint("weight_g >= 0", name="ck_order_items_weight_non_negative"),
        CheckConstraint("splices_count >= 0", name="ck_order_items_splices_count_non_negative"),
    )


class OrderItemExtra(Base):
    """Снапшот дополнительной опции позиции заказа."""

    __tablename__ = "order_item_extras"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    order_item_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("order_items.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    extra_id: Mapped[Optional[int]] = mapped_column(
        Integer,
        ForeignKey("configurator_extras.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    code_snapshot: Mapped[str] = mapped_column(String(100), nullable=False)
    name_snapshot: Mapped[str] = mapped_column(String(255), nullable=False)
    billing_type_snapshot: Mapped[str] = mapped_column(String(50), nullable=False)
    quantity: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    unit_price_eur: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)
    total_eur: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)
    deduplicated: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default=text("false")
    )

    order_item: Mapped["OrderItem"] = relationship("OrderItem", back_populates="extras")
    extra: Mapped[Optional["ConfiguratorExtra"]] = relationship("ConfiguratorExtra")

    __table_args__ = (
        CheckConstraint("quantity >= 1", name="ck_order_item_extras_quantity_positive"),
        CheckConstraint("unit_price_eur >= 0", name="ck_order_item_extras_unit_price_non_negative"),
        CheckConstraint("total_eur >= 0", name="ck_order_item_extras_total_non_negative"),
    )
