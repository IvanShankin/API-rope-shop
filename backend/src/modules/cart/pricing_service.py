from decimal import Decimal, ROUND_HALF_UP
from typing import List, Optional, Sequence, Tuple

from src.modules.base.database_model import Language
from src.modules.cart.exception import CartValidationError
from src.modules.cart.models import Cart, CartItem, CartItemType
from src.modules.cart.models_dto import (
    CartItemCreateDTO,
    CartItemDetailDTO,
    CartItemExtraResponseDTO,
    CartItemResponseDTO,
    CartResponseDTO,
    CatalogCartItemCreateDTO,
    RopeConfigCartItemCreateDTO,
    ServiceCartItemCreateDTO,
)
from src.modules.colors.repository import ColorRepository
from src.modules.configurator_extra.models import BillingType, ConfiguratorExtra
from src.modules.configurator_extra.repository import ConfiguratorExtraRepository
from src.modules.configurator_setting.models import ConfiguratorSetting
from src.modules.configurator_setting.repository import ConfiguratorSettingRepository
from src.modules.products.models import PriceUnit, Product
from src.modules.products.repository import ProductRepository
from src.modules.rope_products.models import RopeConfiguratorSetting
from src.modules.rope_products.repository import ProductVariantRepository, RopeProductRepository
from src.modules.shipping.constants import EU_COUNTRY_CODES
from src.modules.shipping.models_dto import ShippingCalculateRequestDTO, ShippingCalculateResponseDTO
from src.modules.shipping.service import ShippingService
from src.modules.splice_materials.repository import SpliceMaterialRepository
from src.modules.splice_prices.repository import SplicePriceRuleRepository
from src.modules.splice_types.models import SpliceCategory
from src.modules.splice_types.repository import SpliceTypeRepository

_CENT = Decimal("0.01")


def _q2(value: Decimal) -> Decimal:
    return value.quantize(_CENT, rounding=ROUND_HALF_UP)


def _extract_product_name(product: Product, locale: Language) -> str:
    name = product._get_field_with_translation(lambda t: t.name, locale)
    return name or product.slug or f"Product #{product.id}"


def _extract_product_image(product: Product) -> Optional[str]:
    return product.main_image_url


class CartPricingService:
    """
    Серверный расчёт позиций корзины, веса (г), доп. опций, срочности, MwSt.
    и предварительного расчёта доставки DHL. Не доверяет ценам или весу с клиента.
    """

    def __init__(
        self,
        product_repo: ProductRepository,
        rope_product_repo: RopeProductRepository,
        variant_repo: ProductVariantRepository,
        color_repo: ColorRepository,
        splice_type_repo: SpliceTypeRepository,
        splice_material_repo: SpliceMaterialRepository,
        splice_price_repo: SplicePriceRuleRepository,
        extra_repo: ConfiguratorExtraRepository,
        configurator_setting_repo: ConfiguratorSettingRepository,
        shipping_service: Optional[ShippingService] = None,
    ):
        self.product_repo = product_repo
        self.rope_product_repo = rope_product_repo
        self.variant_repo = variant_repo
        self.color_repo = color_repo
        self.splice_type_repo = splice_type_repo
        self.splice_material_repo = splice_material_repo
        self.splice_price_repo = splice_price_repo
        self.extra_repo = extra_repo
        self.configurator_setting_repo = configurator_setting_repo
        self.shipping_service = shipping_service

    async def get_configurator_setting(self) -> Optional[ConfiguratorSetting]:
        return await self.configurator_setting_repo.get_settings()

    async def validate_create_dto(
        self,
        data: CartItemCreateDTO,
        locale: Language,
    ) -> CartItemResponseDTO:
        """Строгая проверка входных данных позиции перед сохранением в корзину."""
        setting = await self.get_configurator_setting()
        seen_fixed: set[int] = set()

        if isinstance(data, CatalogCartItemCreateDTO):
            return await self._resolve_catalog_item(
                item_id=0,
                product_id=data.product_id,
                variant_id=data.variant_id,
                color_id=data.color_id,
                length_m=Decimal(str(data.length_m)) if data.length_m is not None else None,
                quantity=data.quantity,
                locale=locale,
                setting=setting,
            )

        if isinstance(data, RopeConfigCartItemCreateDTO):
            return await self._resolve_rope_config_item(
                item_id=0,
                product_id=data.product_id,
                color_id=data.color_id,
                diameter_mm=Decimal(str(data.diameter_mm)),
                length_m=Decimal(str(data.length_m)),
                quantity=data.quantity,
                end_a_type_id=data.end_a_type_id,
                end_a_eye_size_cm=Decimal(str(data.end_a_eye_size_cm)) if data.end_a_eye_size_cm is not None else None,
                end_b_type_id=data.end_b_type_id,
                end_b_eye_size_cm=Decimal(str(data.end_b_eye_size_cm)) if data.end_b_eye_size_cm is not None else None,
                extra_ids=data.extra_ids,
                locale=locale,
                setting=setting,
                seen_fixed_extra_ids=seen_fixed,
            )

        if isinstance(data, ServiceCartItemCreateDTO):
            return await self._resolve_service_item(
                item_id=0,
                item_type=data.item_type,
                splice_type_id=data.splice_type_id,
                splice_material_id=data.splice_material_id,
                diameter_mm=Decimal(str(data.diameter_mm)),
                eye_size_cm=Decimal(str(data.eye_size_cm)) if data.eye_size_cm is not None else None,
                quantity=data.quantity,
                extra_ids=data.extra_ids,
                locale=locale,
                seen_fixed_extra_ids=seen_fixed,
            )

        raise CartValidationError("Unsupported cart item type")

    async def resolve_stored_item(
        self,
        item: CartItem,
        locale: Language,
        setting: Optional[ConfiguratorSetting],
        seen_fixed_extra_ids: set[int],
    ) -> CartItemResponseDTO:
        extra_ids = [e.extra_id for e in (item.extras or [])]
        try:
            if item.item_type == CartItemType.CATALOG:
                return await self._resolve_catalog_item(
                    item_id=item.id,
                    product_id=item.product_id,
                    variant_id=item.variant_id,
                    color_id=item.color_id,
                    length_m=item.length_m,
                    quantity=item.quantity,
                    locale=locale,
                    setting=setting,
                )
            if item.item_type == CartItemType.ROPE_CONFIG:
                return await self._resolve_rope_config_item(
                    item_id=item.id,
                    product_id=item.product_id,
                    color_id=item.color_id,
                    diameter_mm=item.diameter_mm,
                    length_m=item.length_m,
                    quantity=item.quantity,
                    end_a_type_id=item.end_a_type_id,
                    end_a_eye_size_cm=item.end_a_eye_size_cm,
                    end_b_type_id=item.end_b_type_id,
                    end_b_eye_size_cm=item.end_b_eye_size_cm,
                    extra_ids=extra_ids,
                    locale=locale,
                    setting=setting,
                    seen_fixed_extra_ids=seen_fixed_extra_ids,
                )
            if item.item_type in (CartItemType.SERVICE_LOOP, CartItemType.SERVICE_SPLICE):
                return await self._resolve_service_item(
                    item_id=item.id,
                    item_type=item.item_type,
                    splice_type_id=item.splice_type_id,
                    splice_material_id=item.splice_material_id,
                    diameter_mm=item.diameter_mm,
                    eye_size_cm=item.eye_size_cm,
                    quantity=item.quantity,
                    extra_ids=extra_ids,
                    locale=locale,
                    seen_fixed_extra_ids=seen_fixed_extra_ids,
                )
            raise CartValidationError("Unsupported cart item type")
        except CartValidationError as exc:
            return CartItemResponseDTO(
                id=item.id,
                item_type=item.item_type,
                title=f"Unavailable item #{item.id}",
                quantity=item.quantity,
                is_available=False,
                unavailable_reason=str(exc),
                product_id=item.product_id,
                variant_id=item.variant_id,
                color_id=item.color_id,
                diameter_mm=item.diameter_mm,
                length_m=item.length_m,
                splice_type_id=item.splice_type_id,
                splice_material_id=item.splice_material_id,
                eye_size_cm=item.eye_size_cm,
                is_customer_rope=item.item_type in (CartItemType.SERVICE_LOOP, CartItemType.SERVICE_SPLICE),
            )

    def _compute_splices_count_for_item(self, item_dto: CartItemResponseDTO) -> int:
        return item_dto.splices_count if item_dto.is_available else 0

    def _check_urgent_limit(
        self,
        total_splices: int,
        setting: Optional[ConfiguratorSetting],
    ) -> None:
        if setting and total_splices > setting.urgent_max_splices:
            raise CartValidationError(
                f"Urgent processing exceeds maximum allowed splices ({setting.urgent_max_splices}), "
                f"requested {total_splices}."
            )

    async def build_cart_response(
        self,
        cart: Optional[Cart],
        locale: Language,
        is_guest: bool,
        country_code: Optional[str] = None,
    ) -> CartResponseDTO:
        setting = await self.get_configurator_setting()
        currency = setting.currency.value if setting and hasattr(setting.currency, "value") else "EUR"
        vat_rate = _q2(Decimal(str(setting.vat_rate))) if setting else Decimal("0.00")
        vat_note = setting.vat_note if setting else None
        urgent_max_splices = setting.urgent_max_splices if setting else None

        if cart is None or not cart.items:
            return CartResponseDTO(
                id=cart.id if cart is not None else None,
                is_guest=is_guest,
                is_urgent=bool(cart.is_urgent) if cart is not None else False,
                currency=currency,
                urgent_max_splices=urgent_max_splices,
                vat_rate=vat_rate,
                vat_note=vat_note,
            )

        seen_fixed: set[int] = set()
        resolved_items: List[CartItemResponseDTO] = []
        for item in cart.items:
            resolved_items.append(
                await self.resolve_stored_item(
                    item=item,
                    locale=locale,
                    setting=setting,
                    seen_fixed_extra_ids=seen_fixed,
                )
            )

        available_items = [i for i in resolved_items if i.is_available]
        subtotal = _q2(sum((i.total_eur for i in available_items), Decimal("0.00")))
        total_weight_g = sum(i.weight_g for i in available_items)
        total_splices = sum(self._compute_splices_count_for_item(i) for i in available_items)
        has_customer_rope = any(i.is_customer_rope for i in available_items)
        has_unavailable = any(not i.is_available for i in resolved_items)
        has_missing_weights = any(i.weight_missing for i in available_items)

        urgent_surcharge = Decimal("0.00")
        if cart.is_urgent and available_items:
            surcharge_rate = (
                Decimal(str(setting.urgent_surcharge_per_splice))
                if setting
                else Decimal("10.00")
            )
            billable_units = total_splices if total_splices > 0 else 1
            urgent_surcharge = _q2(Decimal(billable_units) * surcharge_rate)

        total_eur = _q2(subtotal + urgent_surcharge)

        vat_amount = Decimal("0.00")
        if vat_rate > 0 and total_eur > 0:
            divisor = Decimal("1.00") + (vat_rate / Decimal("100"))
            vat_amount = _q2(total_eur - (total_eur / divisor))

        shipping_preview: Optional[ShippingCalculateResponseDTO] = None
        if country_code and self.shipping_service is not None and available_items:
            norm_country = country_code.strip().upper()
            if norm_country in EU_COUNTRY_CODES:
                shipping_preview = await self.shipping_service.calculate_shipping(
                    ShippingCalculateRequestDTO(
                        country_code=norm_country,
                        weight_g=total_weight_g,
                        subtotal_eur=total_eur,
                        force_parcel=has_customer_rope,
                    )
                )

        return CartResponseDTO(
            id=cart.id,
            is_guest=is_guest,
            is_urgent=cart.is_urgent,
            currency=currency,
            items_count=len(resolved_items),
            total_quantity=sum(i.quantity for i in resolved_items),
            total_splices=total_splices,
            urgent_max_splices=urgent_max_splices,
            has_customer_rope=has_customer_rope,
            is_shipping_estimated=has_customer_rope,
            has_unavailable_items=has_unavailable,
            has_missing_weights=has_missing_weights,
            subtotal_eur=subtotal,
            urgent_surcharge_eur=urgent_surcharge,
            total_eur=total_eur,
            vat_rate=vat_rate,
            vat_amount_eur=vat_amount,
            vat_note=vat_note,
            total_weight_g=total_weight_g,
            shipping_preview=shipping_preview,
            items=resolved_items,
        )

    # ==================== Резолверы позиций ====================

    async def _resolve_catalog_item(
        self,
        *,
        item_id: int,
        product_id: Optional[int],
        variant_id: Optional[int],
        color_id: Optional[int],
        length_m: Optional[Decimal],
        quantity: int,
        locale: Language,
        setting: Optional[ConfiguratorSetting],
    ) -> CartItemResponseDTO:
        if not product_id or not variant_id:
            raise CartValidationError("Product or variant was removed")

        product = await self.product_repo.get_by_id(product_id)
        if not product or not product.is_active:
            raise CartValidationError("Product is no longer available")

        variant = await self.variant_repo.get_by_id(variant_id)
        if not variant or not variant.is_active or variant.product_id != product.id:
            raise CartValidationError("Product variant is no longer available")

        color_name: Optional[str] = None
        if color_id is not None:
            color = await self.color_repo.get_by_id(color_id)
            if not color or not color.is_active:
                raise CartValidationError("Selected color is no longer available")
            assigned_color_ids = [c.color_id for c in (product.colors or [])]
            if assigned_color_ids and color_id not in assigned_color_ids:
                raise CartValidationError("Selected color is not allowed for this product")
            color_name = color._get_field_with_translation(lambda t: t.name, locale) or color.code

        price_unit = product.price_unit or PriceUnit.PIECE.value
        unit_price = Decimal(str(variant.price))

        if price_unit == PriceUnit.METER.value:
            if length_m is None or length_m <= 0:
                raise CartValidationError("Length in meters is required for meter-priced products")
            if setting:
                if length_m < Decimal(str(setting.min_length_m)):
                    raise CartValidationError(
                        f"Rope length ({length_m} m) is less than minimum allowed ({setting.min_length_m} m)."
                    )
                if length_m > Decimal(str(setting.max_length_m)):
                    raise CartValidationError(
                        f"Rope length ({length_m} m) exceeds maximum allowed ({setting.max_length_m} m)."
                    )
            effective_length = _q2(length_m)
            base_cost = _q2(unit_price * effective_length * Decimal(quantity))
            display_unit_price = _q2(unit_price * effective_length)
            weight_missing = variant.weight_g is None
            weight_g = (
                int(round(float(Decimal(str(variant.weight_g)) * effective_length * Decimal(quantity))))
                if variant.weight_g is not None
                else 0
            )
        else:
            effective_length = None
            base_cost = _q2(unit_price * Decimal(quantity))
            display_unit_price = _q2(unit_price)
            weight_missing = variant.weight_g is None
            weight_g = (
                int(round(float(Decimal(str(variant.weight_g)) * Decimal(quantity))))
                if variant.weight_g is not None
                else 0
            )

        title = _extract_product_name(product, locale)
        details: List[CartItemDetailDTO] = [
            CartItemDetailDTO(label="Variant", value=variant.variant_name),
        ]
        if variant.size_value is not None:
            details.append(CartItemDetailDTO(label="Size", value=f"{variant.size_value}"))
        if color_name:
            details.append(CartItemDetailDTO(label="Color", value=color_name))
        if effective_length is not None:
            details.append(CartItemDetailDTO(label="Length", value=f"{effective_length} m"))

        return CartItemResponseDTO(
            id=item_id,
            item_type=CartItemType.CATALOG,
            title=title,
            image_url=_extract_product_image(product),
            quantity=quantity,
            is_available=True,
            product_id=product.id,
            variant_id=variant.id,
            color_id=color_id,
            color_name=color_name,
            diameter_mm=Decimal(str(variant.size_value)) if variant.size_value is not None else None,
            length_m=effective_length,
            effective_length_m=effective_length,
            price_unit=price_unit,
            base_cost_eur=base_cost,
            unit_price_eur=display_unit_price,
            total_eur=base_cost,
            weight_g=weight_g,
            weight_missing=weight_missing,
            details=details,
        )

    async def _resolve_end_splice(
        self,
        rope_product: RopeConfiguratorSetting,
        splice_type_id: Optional[int],
        diameter_mm: Decimal,
        quantity: int,
        locale: Language,
    ) -> Tuple[Optional[str], Decimal, bool]:
        if splice_type_id is None:
            return None, Decimal("0.00"), False

        if not rope_product.can_be_spliced:
            raise CartValidationError(f"Rope product {rope_product.product_id} does not support splicing.")

        splice_type = await self.splice_type_repo.get_by_id(splice_type_id)
        if not splice_type or not splice_type.is_active:
            raise CartValidationError(f"SpliceType {splice_type_id} is unavailable.")

        allowed_splices = rope_product.product.allowed_splices if rope_product.product else []
        allowed_ids = [s.splice_type_id for s in (allowed_splices or [])]
        if allowed_ids and splice_type_id not in allowed_ids:
            raise CartValidationError(
                f"Splice type {splice_type_id} is not allowed for rope product {rope_product.product_id}."
            )

        unit_price = await self.splice_price_repo.get_price(
            material_id=rope_product.splice_material_id,
            type_id=splice_type_id,
            diameter=float(diameter_mm),
        )
        if unit_price is None:
            raise CartValidationError(
                f"No pricing rule found for splice type {splice_type_id} and diameter {diameter_mm} mm."
            )

        name = splice_type._get_field_with_translation(lambda t: t.name, locale) or splice_type.code
        cost = _q2(Decimal(str(unit_price)) * Decimal(quantity))
        return name, cost, splice_type.category == SpliceCategory.LOOP

    async def _resolve_extras(
        self,
        extra_ids: Sequence[int],
        *,
        is_rope: bool,
        quantity: int,
        length_m: Optional[Decimal],
        loops_count: int,
        locale: Language,
        seen_fixed_extra_ids: set[int],
    ) -> Tuple[List[CartItemExtraResponseDTO], Decimal]:
        resolved: List[CartItemExtraResponseDTO] = []
        total_extras = Decimal("0.00")

        for extra_id in sorted({int(e) for e in extra_ids}):
            extra: Optional[ConfiguratorExtra] = await self.extra_repo.get_by_id(extra_id)
            if not extra or not extra.is_active:
                raise CartValidationError(f"Configurator extra {extra_id} is unavailable.")

            name = extra._get_field_with_translation(lambda t: t.name, locale) or extra.code
            unit_price = _q2(Decimal(str(extra.price)))
            billing_type = extra.billing_type
            deduplicated = False

            if billing_type == BillingType.FIXED:
                extra_qty = 1
                if extra.id in seen_fixed_extra_ids:
                    cost = Decimal("0.00")
                    deduplicated = True
                else:
                    seen_fixed_extra_ids.add(extra.id)
                    cost = unit_price
            elif billing_type == BillingType.PER_ITEM:
                extra_qty = max(1, quantity)
                cost = _q2(unit_price * Decimal(extra_qty))
            elif billing_type == BillingType.PER_METER:
                if not is_rope or length_m is None or length_m <= 0:
                    raise CartValidationError(
                        f"Extra '{extra.code}' with per-meter billing requires a rope item with length."
                    )
                total_length = length_m * Decimal(quantity)
                extra_qty = max(1, int(round(float(total_length))))
                cost = _q2(unit_price * total_length)
            elif billing_type == BillingType.PER_LOOP:
                total_loops = loops_count * quantity
                if total_loops <= 0:
                    raise CartValidationError(
                        f"Extra '{extra.code}' with per-loop billing requires at least one loop."
                    )
                extra_qty = total_loops
                cost = _q2(unit_price * Decimal(extra_qty))
            else:
                extra_qty = 1
                cost = unit_price

            total_extras += cost
            resolved.append(
                CartItemExtraResponseDTO(
                    extra_id=extra.id,
                    code=extra.code,
                    name=name,
                    billing_type=billing_type.value,
                    quantity=extra_qty,
                    unit_price_eur=unit_price,
                    total_eur=cost,
                    deduplicated=deduplicated,
                )
            )

        return resolved, _q2(total_extras)

    async def _resolve_rope_config_item(
        self,
        *,
        item_id: int,
        product_id: Optional[int],
        color_id: Optional[int],
        diameter_mm: Optional[Decimal],
        length_m: Optional[Decimal],
        quantity: int,
        end_a_type_id: Optional[int],
        end_a_eye_size_cm: Optional[Decimal],
        end_b_type_id: Optional[int],
        end_b_eye_size_cm: Optional[Decimal],
        extra_ids: Sequence[int],
        locale: Language,
        setting: Optional[ConfiguratorSetting],
        seen_fixed_extra_ids: set[int],
    ) -> CartItemResponseDTO:
        if not product_id or not color_id or diameter_mm is None or length_m is None:
            raise CartValidationError("Rope configuration is incomplete or referenced entity was removed")

        if setting:
            if length_m < Decimal(str(setting.min_length_m)):
                raise CartValidationError(
                    f"Rope length ({length_m} m) is less than minimum allowed ({setting.min_length_m} m)."
                )
            if length_m > Decimal(str(setting.max_length_m)):
                raise CartValidationError(
                    f"Rope length ({length_m} m) exceeds maximum allowed ({setting.max_length_m} m)."
                )

        rope_product = await self.rope_product_repo.get_by_product_id(product_id, include_relations=True)
        if not rope_product or not rope_product.product or not rope_product.product.is_active:
            raise CartValidationError("Rope product is no longer available")

        variant = await self.variant_repo.get_by_product_and_size(
            product_id=product_id,
            size_value=float(diameter_mm),
            is_active=True,
        )
        if not variant:
            raise CartValidationError(f"Variant with diameter {diameter_mm} mm is unavailable.")

        color = await self.color_repo.get_by_id(color_id)
        if not color or not color.is_active:
            raise CartValidationError("Selected color is no longer available")

        assigned_color_ids = [c.color_id for c in (rope_product.product.colors or [])]
        if assigned_color_ids and color_id not in assigned_color_ids:
            raise CartValidationError("Selected color is not allowed for this rope product")

        end_a_name, end_a_cost, end_a_is_loop = await self._resolve_end_splice(
            rope_product=rope_product,
            splice_type_id=end_a_type_id,
            diameter_mm=diameter_mm,
            quantity=quantity,
            locale=locale,
        )
        end_b_name, end_b_cost, end_b_is_loop = await self._resolve_end_splice(
            rope_product=rope_product,
            splice_type_id=end_b_type_id,
            diameter_mm=diameter_mm,
            quantity=quantity,
            locale=locale,
        )

        splices_per_item = (1 if end_a_type_id else 0) + (1 if end_b_type_id else 0)
        allowance_m = Decimal("0.00")
        if setting and splices_per_item > 0:
            per_splice = (
                Decimal(str(setting.splice_allowance_until_m))
                if diameter_mm <= Decimal(str(setting.splice_allowance_until_mm))
                else Decimal(str(setting.splice_allowance_over_m))
            )
            allowance_m = _q2(Decimal(splices_per_item) * per_splice)

        effective_length = _q2(length_m + allowance_m)
        price_per_meter = Decimal(str(variant.price))
        rope_cost = _q2(price_per_meter * effective_length * Decimal(quantity))
        base_cost = _q2(rope_cost + end_a_cost + end_b_cost)

        loops_per_item = (1 if end_a_is_loop else 0) + (1 if end_b_is_loop else 0)
        extras, extras_cost = await self._resolve_extras(
            extra_ids=extra_ids,
            is_rope=True,
            quantity=quantity,
            length_m=length_m,
            loops_count=loops_per_item,
            locale=locale,
            seen_fixed_extra_ids=seen_fixed_extra_ids,
        )

        total_eur = _q2(base_cost + extras_cost)
        unit_price_eur = _q2(total_eur / Decimal(quantity)) if quantity > 0 else total_eur

        weight_missing = variant.weight_g is None
        weight_g = (
            int(round(float(Decimal(str(variant.weight_g)) * effective_length * Decimal(quantity))))
            if variant.weight_g is not None
            else 0
        )

        title = _extract_product_name(rope_product.product, locale)
        color_name = color._get_field_with_translation(lambda t: t.name, locale) or color.code
        details = [
            CartItemDetailDTO(label="Diameter", value=f"{diameter_mm} mm"),
            CartItemDetailDTO(label="Length", value=f"{_q2(length_m)} m"),
            CartItemDetailDTO(label="Color", value=color_name),
        ]
        if end_a_name:
            details.append(CartItemDetailDTO(label="End A", value=end_a_name))
        if end_b_name:
            details.append(CartItemDetailDTO(label="End B", value=end_b_name))

        return CartItemResponseDTO(
            id=item_id,
            item_type=CartItemType.ROPE_CONFIG,
            title=title,
            image_url=_extract_product_image(rope_product.product),
            quantity=quantity,
            is_available=True,
            product_id=rope_product.product_id,
            variant_id=variant.id,
            color_id=color.id,
            color_name=color_name,
            diameter_mm=diameter_mm,
            length_m=_q2(length_m),
            allowance_m=allowance_m,
            effective_length_m=effective_length,
            end_a_type_id=end_a_type_id,
            end_a_name=end_a_name,
            end_a_eye_size_cm=end_a_eye_size_cm,
            end_a_cost_eur=end_a_cost,
            end_b_type_id=end_b_type_id,
            end_b_name=end_b_name,
            end_b_eye_size_cm=end_b_eye_size_cm,
            end_b_cost_eur=end_b_cost,
            price_unit=PriceUnit.METER.value,
            splices_count=splices_per_item * quantity,
            is_customer_rope=False,
            base_cost_eur=base_cost,
            extras_cost_eur=extras_cost,
            unit_price_eur=unit_price_eur,
            total_eur=total_eur,
            weight_g=weight_g,
            weight_missing=weight_missing,
            extras=extras,
            details=details,
        )

    async def _resolve_service_item(
        self,
        *,
        item_id: int,
        item_type: CartItemType,
        splice_type_id: Optional[int],
        splice_material_id: Optional[int],
        diameter_mm: Optional[Decimal],
        eye_size_cm: Optional[Decimal],
        quantity: int,
        extra_ids: Sequence[int],
        locale: Language,
        seen_fixed_extra_ids: set[int],
    ) -> CartItemResponseDTO:
        if not splice_type_id or not splice_material_id or diameter_mm is None:
            raise CartValidationError("Service configuration is incomplete or referenced entity was removed")

        splice_type = await self.splice_type_repo.get_by_id(splice_type_id)
        if not splice_type or not splice_type.is_active:
            raise CartValidationError("Selected splice service is no longer available")

        if item_type == CartItemType.SERVICE_LOOP and splice_type.category != SpliceCategory.LOOP:
            raise CartValidationError(
                f"Splice type '{splice_type.code}' is not a loop service."
            )

        splice_material = await self.splice_material_repo.get_by_id(splice_material_id)
        if not splice_material or not splice_material.is_active:
            raise CartValidationError("Selected rope material is no longer available")

        unit_price = await self.splice_price_repo.get_price(
            material_id=splice_material_id,
            type_id=splice_type_id,
            diameter=float(diameter_mm),
        )
        if unit_price is None:
            raise CartValidationError(
                f"No pricing rule found for service {splice_type_id}, material {splice_material_id}, diameter {diameter_mm} mm."
            )

        service_name = splice_type._get_field_with_translation(lambda t: t.name, locale) or splice_type.code
        material_name = splice_material.name
        base_unit = _q2(Decimal(str(unit_price)))
        base_cost = _q2(base_unit * Decimal(quantity))

        is_loop = splice_type.category == SpliceCategory.LOOP
        extras, extras_cost = await self._resolve_extras(
            extra_ids=extra_ids,
            is_rope=False,
            quantity=quantity,
            length_m=None,
            loops_count=1 if is_loop else 0,
            locale=locale,
            seen_fixed_extra_ids=seen_fixed_extra_ids,
        )

        total_eur = _q2(base_cost + extras_cost)
        unit_price_eur = _q2(total_eur / Decimal(quantity)) if quantity > 0 else total_eur

        details = [
            CartItemDetailDTO(label="Material", value=material_name),
            CartItemDetailDTO(label="Diameter", value=f"{diameter_mm} mm"),
        ]
        if eye_size_cm is not None:
            details.append(CartItemDetailDTO(label="Eye size", value=f"{eye_size_cm} cm"))

        return CartItemResponseDTO(
            id=item_id,
            item_type=item_type,
            title=service_name,
            quantity=quantity,
            is_available=True,
            splice_type_id=splice_type.id,
            splice_material_id=splice_material.id,
            material_name=material_name,
            diameter_mm=diameter_mm,
            eye_size_cm=eye_size_cm,
            splices_count=quantity,
            is_customer_rope=True,
            base_cost_eur=base_cost,
            extras_cost_eur=extras_cost,
            unit_price_eur=unit_price_eur,
            total_eur=total_eur,
            weight_g=0,
            weight_missing=False,
            extras=extras,
            details=details,
        )
