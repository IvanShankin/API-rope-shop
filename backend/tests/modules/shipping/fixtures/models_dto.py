from decimal import Decimal
from typing import Optional

from pydantic import BaseModel


class CreateShippingZoneFixtureDTO(BaseModel):
    code: Optional[str] = None
    name: Optional[str] = None
    free_shipping_threshold_eur: Optional[Decimal] = None
    is_default: Optional[bool] = None
    is_active: Optional[bool] = None
    index: Optional[int] = None


class CreateShippingZoneCountryFixtureDTO(BaseModel):
    zone_id: Optional[int] = None
    country_code: Optional[str] = None


class CreateShippingRateFixtureDTO(BaseModel):
    zone_id: Optional[int] = None
    max_weight_g: Optional[int] = None
    price_eur: Optional[Decimal] = None
    is_active: Optional[bool] = None
