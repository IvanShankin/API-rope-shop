import enum
from datetime import datetime
from decimal import Decimal
from typing import TYPE_CHECKING, List, Optional

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    Enum,
    ForeignKey,
    Integer,
    Numeric,
    String,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from src.core.database.database import Base

if TYPE_CHECKING:
    from src.modules.colors.models import Color
    from src.modules.configurator_extra.models import ConfiguratorExtra
    from src.modules.products.models import Product, ProductVariant
    from src.modules.splice_materials.models import SpliceMaterial
    from src.modules.splice_types.models import SpliceType
    from src.modules.users.models import User


class CartItemType(str, enum.Enum):
    CATALOG = "catalog"
    ROPE_CONFIG = "rope_config"
    SERVICE_LOOP = "service_loop"
    SERVICE_SPLICE = "service_splice"


class Cart(Base):
    """
    Корзина покупателя (поддерживает и авторизованных пользователей, и гостей).
    У каждой корзины задан ровно один владелец: user_id ИЛИ guest_token_hash.
    """

    __tablename__ = "carts"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[Optional[int]] = mapped_column(
        Integer,
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=True,
        unique=True,
        index=True,
    )
    guest_token_hash: Mapped[Optional[str]] = mapped_column(
        String(64),
        nullable=True,
        unique=True,
        index=True,
    )
    is_urgent: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=False,
        server_default=text("false"),
    )
    expires_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
        index=True,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )

    user: Mapped[Optional["User"]] = relationship("User")
    items: Mapped[List["CartItem"]] = relationship(
        "CartItem",
        back_populates="cart",
        cascade="all, delete-orphan",
        order_by="CartItem.id",
    )

    __table_args__ = (
        CheckConstraint(
            "(user_id IS NOT NULL) <> (guest_token_hash IS NOT NULL)",
            name="ck_carts_single_owner",
        ),
    )


class CartItem(Base):
    """
    Позиция корзины. Хранит только выбранную конфигурацию и ссылки на сущности.
    Актуальные цены, вес, доступность и локализованные подписи пересчитываются на сервере.
    """

    __tablename__ = "cart_items"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    cart_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("carts.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    item_type: Mapped[CartItemType] = mapped_column(
        Enum(
            CartItemType,
            values_callable=lambda x: [e.value for e in x],
            name="cart_item_type",
            native_enum=False,
            length=30,
        ),
        nullable=False,
    )
    quantity: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    config_hash: Mapped[str] = mapped_column(String(64), nullable=False)

    # Общие и каталожные поля
    product_id: Mapped[Optional[int]] = mapped_column(
        Integer,
        ForeignKey("products.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    variant_id: Mapped[Optional[int]] = mapped_column(
        Integer,
        ForeignKey("product_variants.id", ondelete="SET NULL"),
        nullable=True,
    )
    color_id: Mapped[Optional[int]] = mapped_column(
        Integer,
        ForeignKey("colors.id", ondelete="SET NULL"),
        nullable=True,
    )
    length_m: Mapped[Optional[Decimal]] = mapped_column(Numeric(8, 2), nullable=True)

    # Поля конфигуратора канатов
    diameter_mm: Mapped[Optional[Decimal]] = mapped_column(Numeric(6, 2), nullable=True)
    end_a_type_id: Mapped[Optional[int]] = mapped_column(
        Integer,
        ForeignKey("splice_types.id", ondelete="SET NULL"),
        nullable=True,
    )
    end_a_eye_size_cm: Mapped[Optional[Decimal]] = mapped_column(Numeric(6, 2), nullable=True)
    end_b_type_id: Mapped[Optional[int]] = mapped_column(
        Integer,
        ForeignKey("splice_types.id", ondelete="SET NULL"),
        nullable=True,
    )
    end_b_eye_size_cm: Mapped[Optional[Decimal]] = mapped_column(Numeric(6, 2), nullable=True)

    # Поля услуг ("Только петли" / "Сращивание")
    splice_type_id: Mapped[Optional[int]] = mapped_column(
        Integer,
        ForeignKey("splice_types.id", ondelete="SET NULL"),
        nullable=True,
    )
    splice_material_id: Mapped[Optional[int]] = mapped_column(
        Integer,
        ForeignKey("splice_materials.id", ondelete="SET NULL"),
        nullable=True,
    )
    eye_size_cm: Mapped[Optional[Decimal]] = mapped_column(Numeric(6, 2), nullable=True)

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )

    cart: Mapped["Cart"] = relationship("Cart", back_populates="items")
    product: Mapped[Optional["Product"]] = relationship("Product")
    variant: Mapped[Optional["ProductVariant"]] = relationship("ProductVariant")
    color: Mapped[Optional["Color"]] = relationship("Color")
    extras: Mapped[List["CartItemExtra"]] = relationship(
        "CartItemExtra",
        back_populates="cart_item",
        cascade="all, delete-orphan",
        order_by="CartItemExtra.id",
    )

    __table_args__ = (
        UniqueConstraint("cart_id", "config_hash", name="uq_cart_items_cart_config_hash"),
        CheckConstraint("quantity >= 1 AND quantity <= 10000", name="ck_cart_items_quantity_range"),
    )


class CartItemExtra(Base):
    """Выбранные дополнительные опции конфигуратора для позиции корзины."""

    __tablename__ = "cart_item_extras"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    cart_item_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("cart_items.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    extra_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("configurator_extras.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    cart_item: Mapped["CartItem"] = relationship("CartItem", back_populates="extras")
    extra: Mapped["ConfiguratorExtra"] = relationship("ConfiguratorExtra")

    __table_args__ = (
        UniqueConstraint("cart_item_id", "extra_id", name="uq_cart_item_extras_item_extra"),
    )
