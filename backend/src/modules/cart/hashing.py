import hashlib
import json
from decimal import Decimal, ROUND_HALF_UP
from typing import Optional, Sequence

from src.modules.cart.models import CartItemType


def hash_guest_token(raw_token: str) -> str:
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()


def _norm_dec(value: Decimal | float | int | None) -> Optional[str]:
    if value is None:
        return None
    return str(Decimal(str(value)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))


def compute_item_config_hash(
    item_type: CartItemType,
    *,
    product_id: Optional[int] = None,
    variant_id: Optional[int] = None,
    color_id: Optional[int] = None,
    length_m: Decimal | float | None = None,
    diameter_mm: Decimal | float | None = None,
    end_a_type_id: Optional[int] = None,
    end_a_eye_size_cm: Decimal | float | None = None,
    end_b_type_id: Optional[int] = None,
    end_b_eye_size_cm: Decimal | float | None = None,
    splice_type_id: Optional[int] = None,
    splice_material_id: Optional[int] = None,
    eye_size_cm: Decimal | float | None = None,
    extra_ids: Sequence[int] = (),
) -> str:
    """Формирует детерминированный SHA-256 хеш конфигурации для дедупликации позиций в корзине."""
    payload = {
        "item_type": item_type.value,
        "product_id": product_id,
        "variant_id": variant_id,
        "color_id": color_id,
        "length_m": _norm_dec(length_m),
        "diameter_mm": _norm_dec(diameter_mm),
        "end_a_type_id": end_a_type_id,
        "end_a_eye_size_cm": _norm_dec(end_a_eye_size_cm),
        "end_b_type_id": end_b_type_id,
        "end_b_eye_size_cm": _norm_dec(end_b_eye_size_cm),
        "splice_type_id": splice_type_id,
        "splice_material_id": splice_material_id,
        "eye_size_cm": _norm_dec(eye_size_cm),
        "extra_ids": sorted({int(e) for e in extra_ids}),
    }
    encoded = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()
