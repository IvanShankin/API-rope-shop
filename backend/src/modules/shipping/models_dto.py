import re
from datetime import datetime
from decimal import Decimal
from typing import Any, List, Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator

from src.modules.base.orm_dto import ORMDTO

_ZONE_CODE_RE = re.compile(r"^[A-Z0-9][A-Z0-9_-]{1,49}$")


def _normalize_country_code(value: Any) -> Any:
    if isinstance(value, str):
        return value.strip().upper()
    return value


def _normalize_zone_code(value: Any) -> Any:
    if isinstance(value, str):
        return value.strip().upper()
    return value


class ShippingRateResponseDTO(ORMDTO):
    id: int
    zone_id: int
    max_weight_g: int
    price_eur: Decimal
    is_active: bool


class ShippingZoneResponseDTO(BaseModel):
    id: int
    code: str
    name: str
    free_shipping_threshold_eur: Optional[Decimal] = None
    is_default: bool
    is_active: bool
    index: int
    countries: List[str] = Field(default_factory=list)
    rates: List[ShippingRateResponseDTO] = Field(default_factory=list)
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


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
    country_code: str = Field(min_length=2, max_length=2)
    weight_g: int = Field(ge=0)
    subtotal_eur: Decimal = Field(ge=0)
    force_parcel: bool = False

    @field_validator("country_code", mode="before")
    @classmethod
    def normalize_country(cls, value: Any) -> Any:
        return _normalize_country_code(value)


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
    max_weight_g: int = Field(gt=0)
    price_eur: Decimal = Field(ge=0, max_digits=10, decimal_places=2)
    is_active: bool = True


class ShippingRateUpdateRequestDTO(BaseModel):
    max_weight_g: Optional[int] = Field(default=None, gt=0)
    price_eur: Optional[Decimal] = Field(default=None, ge=0, max_digits=10, decimal_places=2)
    is_active: Optional[bool] = None

    model_config = ConfigDict(extra="forbid")


class ShippingRateBulkItemDTO(BaseModel):
    max_weight_g: int = Field(gt=0)
    price_eur: Decimal = Field(ge=0, max_digits=10, decimal_places=2)
    is_active: bool = True


class ShippingZoneRatesBulkRequestDTO(BaseModel):
    rates: List[ShippingRateBulkItemDTO] = Field(min_length=1)


class ShippingZoneCountriesUpdateRequestDTO(BaseModel):
    countries: List[str] = Field(default_factory=list)

    @field_validator("countries", mode="before")
    @classmethod
    def normalize_countries(cls, value: Any) -> Any:
        if isinstance(value, list):
            return [_normalize_country_code(item) for item in value]
        return value


class ShippingZoneCreateRequestDTO(BaseModel):
    code: str = Field(min_length=2, max_length=50)
    name: str = Field(min_length=1, max_length=255)
    free_shipping_threshold_eur: Optional[Decimal] = Field(default=None, ge=0, max_digits=10, decimal_places=2)
    is_default: bool = False
    is_active: bool = True
    index: int = Field(default=0, ge=0)
    countries: List[str] = Field(default_factory=list)
    copy_rates_from_zone_id: Optional[int] = None

    @field_validator("code", mode="before")
    @classmethod
    def validate_code(cls, value: Any) -> Any:
        normalized = _normalize_zone_code(value)
        if isinstance(normalized, str) and not _ZONE_CODE_RE.fullmatch(normalized):
            raise ValueError("Zone code must match ^[A-Z0-9][A-Z0-9_-]{1,49}$")
        return normalized

    @field_validator("countries", mode="before")
    @classmethod
    def normalize_countries(cls, value: Any) -> Any:
        if isinstance(value, list):
            return [_normalize_country_code(item) for item in value]
        return value


class ShippingZoneUpdateRequestDTO(BaseModel):
    code: Optional[str] = Field(default=None, min_length=2, max_length=50)
    name: Optional[str] = Field(default=None, min_length=1, max_length=255)
    free_shipping_threshold_eur: Optional[Decimal] = Field(default=None, ge=0, max_digits=10, decimal_places=2)
    is_default: Optional[bool] = None
    is_active: Optional[bool] = None
    index: Optional[int] = Field(default=None, ge=0)

    model_config = ConfigDict(extra="forbid")

    @field_validator("code", mode="before")
    @classmethod
    def validate_code(cls, value: Any) -> Any:
        if value is None:
            return None
        normalized = _normalize_zone_code(value)
        if isinstance(normalized, str) and not _ZONE_CODE_RE.fullmatch(normalized):
            raise ValueError("Zone code must match ^[A-Z0-9][A-Z0-9_-]{1,49}$")
        return normalized
