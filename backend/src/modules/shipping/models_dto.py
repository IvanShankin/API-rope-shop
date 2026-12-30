from datetime import datetime
from decimal import Decimal
from typing import Annotated, List, Optional

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

from src.modules.base.orm_dto import ORMDTO

MAX_SHIPPING_WEIGHT_G = 10_000_000
MAX_SHIPPING_SUBTOTAL_EUR = Decimal("10000000.00")
MAX_SHIPPING_RATES_COUNT = 100
MAX_SHIPPING_COUNTRIES_COUNT = 100

CountryCodeStr = Annotated[
    str,
    StringConstraints(strip_whitespace=True, to_upper=True, min_length=2, max_length=2),
]
ZoneCodeStr = Annotated[
    str,
    StringConstraints(
        strip_whitespace=True,
        to_upper=True,
        min_length=2,
        max_length=50,
        pattern=r"^[A-Za-z0-9][A-Za-z0-9_-]{1,49}$",
    ),
]


class ShippingRateResponseDTO(ORMDTO):
    id: int
    zone_id: int
    max_weight_g: int
    price_eur: Decimal
    is_active: bool


class ShippingZoneResponseDTO(ORMDTO):
    id: int
    code: str
    name: str
    free_shipping_threshold_eur: Optional[Decimal] = None
    is_default: bool
    is_active: bool
    index: int
    countries: List[str] = Field(default_factory=list, validation_alias="country_codes")
    rates: List[ShippingRateResponseDTO] = Field(default_factory=list)
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True, populate_by_name=True)


class ShippingZoneInsertDTO(BaseModel):
    code: str
    name: str
    free_shipping_threshold_eur: Optional[Decimal] = None
    is_default: bool = False
    is_active: bool = True
    index: int = 0


class ShippingRateInsertDTO(BaseModel):
    zone_id: int
    max_weight_g: int
    price_eur: Decimal
    is_active: bool = True


class ShippingPublicZoneDTO(BaseModel):
    code: str
    name: str
    free_shipping_threshold_eur: Optional[Decimal] = None
    is_default: bool
    countries: List[str] = Field(default_factory=list)
    rates: List[ShippingRateResponseDTO] = Field(default_factory=list)


class ShippingTariffsPublicResponseDTO(BaseModel):
    packaging_weight_g: int
    zones: List[ShippingPublicZoneDTO] = Field(default_factory=list)


class ShippingCalculateRequestDTO(BaseModel):
    country_code: CountryCodeStr
    weight_g: int = Field(ge=0, le=MAX_SHIPPING_WEIGHT_G)
    subtotal_eur: Decimal = Field(
        ge=0,
        le=MAX_SHIPPING_SUBTOTAL_EUR,
        max_digits=12,
        allow_inf_nan=False,
    )
    force_parcel: bool = False


class ShippingCalculateResponseDTO(BaseModel):
    country_code: str
    zone_code: str
    zone_name: str
    items_weight_g: int
    packaging_weight_g: int
    total_weight_g: int
    parcels_count: int
    shipping_eur: Decimal
    free_shipping_applied: bool
    free_shipping_threshold_eur: Optional[Decimal] = None
    amount_to_free_shipping_eur: Optional[Decimal] = None


class ShippingRateCreateRequestDTO(BaseModel):
    max_weight_g: int = Field(gt=0, le=MAX_SHIPPING_WEIGHT_G)
    price_eur: Decimal = Field(ge=0, max_digits=10, decimal_places=2)
    is_active: bool = True


class ShippingRateUpdateRequestDTO(BaseModel):
    max_weight_g: Optional[int] = Field(default=None, gt=0, le=MAX_SHIPPING_WEIGHT_G)
    price_eur: Optional[Decimal] = Field(default=None, ge=0, max_digits=10, decimal_places=2)
    is_active: Optional[bool] = None

    model_config = ConfigDict(extra="forbid")


class ShippingRateBulkItemDTO(BaseModel):
    max_weight_g: int = Field(gt=0, le=MAX_SHIPPING_WEIGHT_G)
    price_eur: Decimal = Field(ge=0, max_digits=10, decimal_places=2)
    is_active: bool = True


class ShippingZoneRatesBulkRequestDTO(BaseModel):
    rates: List[ShippingRateBulkItemDTO] = Field(min_length=1, max_length=MAX_SHIPPING_RATES_COUNT)


class ShippingZoneCountriesUpdateRequestDTO(BaseModel):
    countries: List[CountryCodeStr] = Field(default_factory=list, max_length=MAX_SHIPPING_COUNTRIES_COUNT)


class ShippingZoneCreateRequestDTO(BaseModel):
    code: ZoneCodeStr
    name: str = Field(min_length=1, max_length=255)
    free_shipping_threshold_eur: Optional[Decimal] = Field(default=None, ge=0, max_digits=10, decimal_places=2)
    is_default: bool = False
    is_active: bool = True
    index: int = Field(default=0, ge=0)
    countries: List[CountryCodeStr] = Field(default_factory=list, max_length=MAX_SHIPPING_COUNTRIES_COUNT)
    copy_rates_from_zone_id: Optional[int] = None

    model_config = ConfigDict(str_strip_whitespace=True)


class ShippingZoneUpdateRequestDTO(BaseModel):
    code: Optional[ZoneCodeStr] = None
    name: Optional[str] = Field(default=None, min_length=1, max_length=255)
    free_shipping_threshold_eur: Optional[Decimal] = Field(default=None, ge=0, max_digits=10, decimal_places=2)
    is_default: Optional[bool] = None
    is_active: Optional[bool] = None
    index: Optional[int] = Field(default=None, ge=0)

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
