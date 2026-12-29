from datetime import datetime
from decimal import Decimal
from typing import Annotated, List, Literal, Optional, Union

from pydantic import BaseModel, ConfigDict, Field, field_validator

from src.modules.cart.models import CartItem, CartItemType
from src.modules.shipping.models_dto import ShippingCalculateResponseDTO


def _unique_sorted_ids(value: List[int]) -> List[int]:
    return sorted({int(v) for v in value})


# ==================== Входные DTO позиций ====================


class CatalogCartItemCreateDTO(BaseModel):
    item_type: Literal[CartItemType.CATALOG] = CartItemType.CATALOG
    product_id: int = Field(..., gt=0)
    variant_id: int = Field(..., gt=0)
    color_id: Optional[int] = Field(default=None, gt=0)
    length_m: Optional[float] = Field(default=None, gt=0, le=10000)
    quantity: int = Field(default=1, ge=1, le=10000)
    is_urgent: Optional[bool] = None

    model_config = ConfigDict(extra="forbid")


class RopeConfigCartItemCreateDTO(BaseModel):
    item_type: Literal[CartItemType.ROPE_CONFIG] = CartItemType.ROPE_CONFIG
    product_id: int = Field(..., gt=0)
    color_id: int = Field(..., gt=0)
    diameter_mm: float = Field(..., gt=0, le=200)
    length_m: float = Field(..., gt=0, le=10000)
    quantity: int = Field(default=1, ge=1, le=10000)
    end_a_type_id: Optional[int] = Field(default=None, gt=0)
    end_a_eye_size_cm: Optional[float] = Field(default=None, ge=0, le=1000)
    end_b_type_id: Optional[int] = Field(default=None, gt=0)
    end_b_eye_size_cm: Optional[float] = Field(default=None, ge=0, le=1000)
    extra_ids: List[int] = Field(default_factory=list, max_length=50)
    is_urgent: Optional[bool] = None

    model_config = ConfigDict(extra="forbid")

    @field_validator("extra_ids")
    @classmethod
    def normalize_extra_ids(cls, value: List[int]) -> List[int]:
        if any(v <= 0 for v in value):
            raise ValueError("Extra IDs must be positive integers")
        return _unique_sorted_ids(value)


class ServiceCartItemCreateDTO(BaseModel):
    item_type: Literal[CartItemType.SERVICE_LOOP, CartItemType.SERVICE_SPLICE]
    splice_type_id: int = Field(..., gt=0)
    splice_material_id: int = Field(..., gt=0)
    diameter_mm: float = Field(..., gt=0, le=200)
    eye_size_cm: Optional[float] = Field(default=None, ge=0, le=1000)
    quantity: int = Field(default=1, ge=1, le=10000)
    extra_ids: List[int] = Field(default_factory=list, max_length=50)
    is_urgent: Optional[bool] = None

    model_config = ConfigDict(extra="forbid")

    @field_validator("extra_ids")
    @classmethod
    def normalize_extra_ids(cls, value: List[int]) -> List[int]:
        if any(v <= 0 for v in value):
            raise ValueError("Extra IDs must be positive integers")
        return _unique_sorted_ids(value)


CartItemCreateDTO = Annotated[
    Union[CatalogCartItemCreateDTO, RopeConfigCartItemCreateDTO, ServiceCartItemCreateDTO],
    Field(discriminator="item_type"),
]


class CartItemUpdateDTO(BaseModel):
    quantity: int = Field(..., ge=1, le=10000)

    model_config = ConfigDict(extra="forbid")


class CartUpdateDTO(BaseModel):
    is_urgent: bool

    model_config = ConfigDict(extra="forbid")


class CartMergeRequestDTO(BaseModel):
    # Опциональный fallback для переноса позиций из localStorage (кроме cookie / X-Cart-Token)
    items: List[CartItemCreateDTO] = Field(default_factory=list, max_length=50)

    model_config = ConfigDict(extra="forbid")


# ==================== Внутренние Insert / Patch DTO ====================


class CartInsertDTO(BaseModel):
    user_id: Optional[int] = None
    guest_token_hash: Optional[str] = None
    is_urgent: bool = False
    expires_at: Optional[datetime] = None


class CartPatchDTO(BaseModel):
    is_urgent: Optional[bool] = None
    expires_at: Optional[datetime] = None


class CartItemInsertDTO(BaseModel):
    cart_id: int
    item_type: CartItemType
    quantity: int
    config_hash: str
    product_id: Optional[int] = None
    variant_id: Optional[int] = None
    color_id: Optional[int] = None
    length_m: Optional[Decimal] = None
    diameter_mm: Optional[Decimal] = None
    end_a_type_id: Optional[int] = None
    end_a_eye_size_cm: Optional[Decimal] = None
    end_b_type_id: Optional[int] = None
    end_b_eye_size_cm: Optional[Decimal] = None
    splice_type_id: Optional[int] = None
    splice_material_id: Optional[int] = None
    eye_size_cm: Optional[Decimal] = None

    model_config = ConfigDict(from_attributes=True)

    @classmethod
    def from_create_dto(
        cls,
        *,
        cart_id: int,
        data: CartItemCreateDTO,
        config_hash: str,
        resolved_length_m: Optional[Decimal] = None,
    ) -> "CartItemInsertDTO":
        payload = data.model_dump(exclude={"extra_ids", "is_urgent"})
        if isinstance(data, CatalogCartItemCreateDTO):
            payload["length_m"] = resolved_length_m
        elif isinstance(data, RopeConfigCartItemCreateDTO) and data.length_m is not None:
            payload["length_m"] = Decimal(str(data.length_m))
        for dec_field in ("diameter_mm", "end_a_eye_size_cm", "end_b_eye_size_cm", "eye_size_cm"):
            if payload.get(dec_field) is not None:
                payload[dec_field] = Decimal(str(payload[dec_field]))
        return cls(cart_id=cart_id, config_hash=config_hash, **payload)

    @classmethod
    def from_orm_item(cls, *, cart_id: int, item: CartItem) -> "CartItemInsertDTO":
        base = cls.model_validate(item)
        return base.model_copy(update={"cart_id": cart_id})


# ==================== Выходные DTO ====================


class CartItemDetailDTO(BaseModel):
    label: str
    value: str


class CartItemExtraResponseDTO(BaseModel):
    extra_id: int
    code: str
    name: str
    billing_type: str
    quantity: int
    unit_price_eur: Decimal
    total_eur: Decimal
    deduplicated: bool = False


class CartItemResponseDTO(BaseModel):
    id: int
    item_type: CartItemType
    title: str
    image_url: Optional[str] = None
    quantity: int
    is_available: bool = True
    unavailable_reason: Optional[str] = None

    # Ссылки и конфигурация
    product_id: Optional[int] = None
    variant_id: Optional[int] = None
    color_id: Optional[int] = None
    color_name: Optional[str] = None
    diameter_mm: Optional[Decimal] = None
    length_m: Optional[Decimal] = None
    allowance_m: Optional[Decimal] = None
    effective_length_m: Optional[Decimal] = None
    end_a_type_id: Optional[int] = None
    end_a_name: Optional[str] = None
    end_a_eye_size_cm: Optional[Decimal] = None
    end_a_cost_eur: Decimal = Decimal("0.00")
    end_b_type_id: Optional[int] = None
    end_b_name: Optional[str] = None
    end_b_eye_size_cm: Optional[Decimal] = None
    end_b_cost_eur: Decimal = Decimal("0.00")
    splice_type_id: Optional[int] = None
    splice_material_id: Optional[int] = None
    material_name: Optional[str] = None
    eye_size_cm: Optional[Decimal] = None
    price_unit: Optional[str] = None
    splices_count: int = 0
    is_customer_rope: bool = False

    # Рассчитанные на сервере значения
    base_cost_eur: Decimal = Decimal("0.00")
    extras_cost_eur: Decimal = Decimal("0.00")
    unit_price_eur: Decimal = Decimal("0.00")
    total_eur: Decimal = Decimal("0.00")
    weight_g: int = 0
    weight_missing: bool = False
    extras: List[CartItemExtraResponseDTO] = Field(default_factory=list)
    details: List[CartItemDetailDTO] = Field(default_factory=list)


class CartCountResponseDTO(BaseModel):
    items_count: int
    total_quantity: int


class CartResponseDTO(BaseModel):
    id: Optional[int] = None
    is_guest: bool = True
    is_urgent: bool = False
    currency: str = "EUR"
    items_count: int = 0
    total_quantity: int = 0
    total_splices: int = 0
    urgent_max_splices: Optional[int] = None
    has_customer_rope: bool = False
    is_shipping_estimated: bool = False
    has_unavailable_items: bool = False
    has_missing_weights: bool = False

    subtotal_eur: Decimal = Decimal("0.00")
    urgent_surcharge_eur: Decimal = Decimal("0.00")
    total_eur: Decimal = Decimal("0.00")
    vat_rate: Decimal = Decimal("0.00")
    vat_amount_eur: Decimal = Decimal("0.00")
    vat_note: Optional[str] = None
    total_weight_g: int = 0

    shipping_preview: Optional[ShippingCalculateResponseDTO] = None
    items: List[CartItemResponseDTO] = Field(default_factory=list)


class CartMergeSkippedItemDTO(BaseModel):
    item_type: str
    reason: str


class CartMergeResponseDTO(CartResponseDTO):
    merged_count: int = 0
    skipped_items: List[CartMergeSkippedItemDTO] = Field(default_factory=list)
    warnings: List[str] = Field(default_factory=list)
