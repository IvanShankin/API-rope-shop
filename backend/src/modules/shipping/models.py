from datetime import datetime
from decimal import Decimal
from typing import List, Optional

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from src.core.database.database import Base


class ShippingZone(Base):
    """
    Зона доставки DHL (например: DE, CZ, EU).
    Ровно одна зона может быть помечена is_default=True — она применяется ко всем
    странам из EU_COUNTRY_CODES, для которых не задана явная привязка в shipping_zone_countries.
    """

    __tablename__ = "shipping_zones"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    code: Mapped[str] = mapped_column(String(50), unique=True, nullable=False)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    free_shipping_threshold_eur: Mapped[Optional[Decimal]] = mapped_column(
        Numeric(10, 2),
        nullable=True,
    )
    is_default: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=False,
        server_default=text("false"),
    )
    is_active: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=True,
        server_default=text("true"),
    )
    index: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=0,
        server_default="0",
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

    countries: Mapped[List["ShippingZoneCountry"]] = relationship(
        "ShippingZoneCountry",
        back_populates="zone",
    )
    rates: Mapped[List["ShippingRate"]] = relationship(
        "ShippingRate",
        back_populates="zone",
        order_by="ShippingRate.max_weight_g",
    )

    @property
    def country_codes(self) -> List[str]:
        if "countries" not in self.__dict__ or not self.countries:
            return []
        return sorted(c.country_code for c in self.countries)

    __table_args__ = (
        CheckConstraint(
            "free_shipping_threshold_eur IS NULL OR free_shipping_threshold_eur >= 0",
            name="ck_shipping_zones_free_threshold_non_negative",
        ),
        Index(
            "uq_shipping_zones_single_default",
            "is_default",
            unique=True,
            postgresql_where=text("is_default = true"),
        ),
    )


class ShippingZoneCountry(Base):
    """Явная привязка страны ЕС к зоне доставки (1 страна = максимум 1 зона)."""

    __tablename__ = "shipping_zone_countries"

    country_code: Mapped[str] = mapped_column(String(2), primary_key=True)
    zone_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("shipping_zones.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )

    zone: Mapped["ShippingZone"] = relationship(
        "ShippingZone",
        back_populates="countries",
    )


class ShippingRate(Base):
    """Весовая ступень тарифа доставки внутри зоны (по верхнему порогу max_weight_g)."""

    __tablename__ = "shipping_rates"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    zone_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("shipping_zones.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    max_weight_g: Mapped[int] = mapped_column(Integer, nullable=False)
    price_eur: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)
    is_active: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=True,
        server_default=text("true"),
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

    zone: Mapped["ShippingZone"] = relationship(
        "ShippingZone",
        back_populates="rates",
    )

    __table_args__ = (
        UniqueConstraint("zone_id", "max_weight_g", name="uq_shipping_rates_zone_max_weight"),
        CheckConstraint("max_weight_g > 0", name="ck_shipping_rates_max_weight_positive"),
        CheckConstraint("price_eur >= 0", name="ck_shipping_rates_price_non_negative"),
    )
