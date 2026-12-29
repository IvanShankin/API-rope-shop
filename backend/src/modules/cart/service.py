import secrets
from datetime import datetime, timedelta, UTC
from decimal import Decimal
from typing import List, Optional, Tuple

from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from src.modules.base.database_model import DEFAULT_LOCALE, Language
from src.modules.base.exception import ServiceException
from src.modules.cart.exception import (
    CartItemNotFound,
    CartLimitExceeded,
    CartValidationError,
)
from src.modules.cart.hashing import compute_item_config_hash, hash_guest_token
from src.modules.cart.models import Cart, CartItem, CartItemType
from src.modules.cart.models_dto import (
    CartCountResponseDTO,
    CartItemCreateDTO,
    CartItemUpdateDTO,
    CartMergeRequestDTO,
    CartMergeResponseDTO,
    CartMergeSkippedItemDTO,
    CartResponseDTO,
    CartUpdateDTO,
    CatalogCartItemCreateDTO,
    RopeConfigCartItemCreateDTO,
    ServiceCartItemCreateDTO,
)
from src.modules.cart.pricing_service import CartPricingService
from src.modules.cart.repository import CartItemRepository, CartRepository
from src.modules.users.models_dto import UserDTO

MAX_CART_ITEMS = 50
MAX_QUANTITY_PER_ITEM = 10000
GUEST_CART_TTL_DAYS = 30
GUEST_CART_COOKIE_NAME = "rpl_cart_token"
GUEST_CART_HEADER_NAME = "X-Cart-Token"


def _build_item_fields(
    data: CartItemCreateDTO,
    *,
    resolved_length_m: Optional[Decimal] = None,
) -> tuple[dict, List[int], str]:
    if isinstance(data, CatalogCartItemCreateDTO):
        effective_length = resolved_length_m
        fields = {
            "item_type": CartItemType.CATALOG,
            "product_id": data.product_id,
            "variant_id": data.variant_id,
            "color_id": data.color_id,
            "length_m": effective_length,
        }
        config_hash = compute_item_config_hash(
            CartItemType.CATALOG,
            product_id=data.product_id,
            variant_id=data.variant_id,
            color_id=data.color_id,
            length_m=effective_length,
        )
        return fields, [], config_hash

    if isinstance(data, RopeConfigCartItemCreateDTO):
        fields = {
            "item_type": CartItemType.ROPE_CONFIG,
            "product_id": data.product_id,
            "color_id": data.color_id,
            "diameter_mm": Decimal(str(data.diameter_mm)),
            "length_m": Decimal(str(data.length_m)),
            "end_a_type_id": data.end_a_type_id,
            "end_a_eye_size_cm": Decimal(str(data.end_a_eye_size_cm)) if data.end_a_eye_size_cm is not None else None,
            "end_b_type_id": data.end_b_type_id,
            "end_b_eye_size_cm": Decimal(str(data.end_b_eye_size_cm)) if data.end_b_eye_size_cm is not None else None,
        }
        config_hash = compute_item_config_hash(
            CartItemType.ROPE_CONFIG,
            product_id=data.product_id,
            color_id=data.color_id,
            diameter_mm=data.diameter_mm,
            length_m=data.length_m,
            end_a_type_id=data.end_a_type_id,
            end_a_eye_size_cm=data.end_a_eye_size_cm,
            end_b_type_id=data.end_b_type_id,
            end_b_eye_size_cm=data.end_b_eye_size_cm,
            extra_ids=data.extra_ids,
        )
        return fields, list(data.extra_ids), config_hash

    if isinstance(data, ServiceCartItemCreateDTO):
        fields = {
            "item_type": data.item_type,
            "splice_type_id": data.splice_type_id,
            "splice_material_id": data.splice_material_id,
            "diameter_mm": Decimal(str(data.diameter_mm)),
            "eye_size_cm": Decimal(str(data.eye_size_cm)) if data.eye_size_cm is not None else None,
        }
        config_hash = compute_item_config_hash(
            data.item_type,
            splice_type_id=data.splice_type_id,
            splice_material_id=data.splice_material_id,
            diameter_mm=data.diameter_mm,
            eye_size_cm=data.eye_size_cm,
            extra_ids=data.extra_ids,
        )
        return fields, list(data.extra_ids), config_hash

    raise CartValidationError("Unsupported cart item type")


class CartService:

    def __init__(
        self,
        cart_repo: CartRepository,
        cart_item_repo: CartItemRepository,
        pricing_service: CartPricingService,
        session_db: AsyncSession,
    ):
        self.cart_repo = cart_repo
        self.cart_item_repo = cart_item_repo
        self.pricing_service = pricing_service
        self.session_db = session_db

    @staticmethod
    def _guest_expires_at() -> datetime:
        return datetime.now(UTC) + timedelta(days=GUEST_CART_TTL_DAYS)

    @staticmethod
    def _effective_country_code(user: Optional[UserDTO], country_code: Optional[str]) -> Optional[str]:
        if country_code:
            return country_code.strip().upper()
        if user and user.default_country_code:
            return user.default_country_code.strip().upper()
        return None

    async def _find_cart(
        self,
        user: Optional[UserDTO],
        raw_guest_token: Optional[str],
        include_items: bool = True,
    ) -> Optional[Cart]:
        if user is not None:
            return await self.cart_repo.get_by_user_id(user.id, include_items=include_items)
        if raw_guest_token:
            return await self.cart_repo.get_by_guest_token_hash(
                hash_guest_token(raw_guest_token),
                include_items=include_items,
            )
        return None

    async def _get_or_create_cart(
        self,
        user: Optional[UserDTO],
        raw_guest_token: Optional[str],
    ) -> Tuple[Cart, Optional[str]]:
        """
        Возвращает существующую или создаёт новую корзину.
        Для гостя без валидного токена возвращает (cart, new_raw_guest_token).
        """
        existing = await self._find_cart(user=user, raw_guest_token=raw_guest_token, include_items=True)
        if existing is not None:
            return existing, None

        if user is not None:
            try:
                cart = self.cart_repo.create_cart(
                    {
                        "user_id": user.id,
                        "guest_token_hash": None,
                        "is_urgent": False,
                        "expires_at": None,
                    }
                )
                await self.session_db.flush()
                return (await self.cart_repo.get_by_id_with_items(cart.id)) or cart, None
            except IntegrityError:
                await self.session_db.rollback()
                cart = await self.cart_repo.get_by_user_id(user.id, include_items=True)
                if cart is not None:
                    return cart, None
                raise

        new_raw_token = secrets.token_urlsafe(32)
        cart = self.cart_repo.create_cart(
            {
                "user_id": None,
                "guest_token_hash": hash_guest_token(new_raw_token),
                "is_urgent": False,
                "expires_at": self._guest_expires_at(),
            }
        )
        await self.session_db.flush()
        return (await self.cart_repo.get_by_id_with_items(cart.id)) or cart, new_raw_token

    async def _validate_urgent_splices_for_cart(
        self,
        cart: Cart,
        locale: Language,
    ) -> None:
        summary = await self.pricing_service.build_cart_response(
            cart=cart,
            locale=locale,
            is_guest=cart.user_id is None,
        )
        if summary.urgent_max_splices is not None and summary.total_splices > summary.urgent_max_splices:
            raise CartValidationError(
                f"Urgent processing exceeds maximum allowed splices ({summary.urgent_max_splices}), "
                f"requested {summary.total_splices}."
            )

    # ==================== Публичные операции ====================

    async def get_cart(
        self,
        user: Optional[UserDTO],
        raw_guest_token: Optional[str],
        locale: Language = DEFAULT_LOCALE,
        country_code: Optional[str] = None,
    ) -> CartResponseDTO:
        cart = await self._find_cart(user=user, raw_guest_token=raw_guest_token, include_items=True)
        return await self.pricing_service.build_cart_response(
            cart=cart,
            locale=locale,
            is_guest=user is None,
            country_code=self._effective_country_code(user, country_code),
        )

    async def get_count(
        self,
        user: Optional[UserDTO],
        raw_guest_token: Optional[str],
    ) -> CartCountResponseDTO:
        cart = await self._find_cart(user=user, raw_guest_token=raw_guest_token, include_items=True)
        if cart is None or not cart.items:
            return CartCountResponseDTO(items_count=0, total_quantity=0)
        return CartCountResponseDTO(
            items_count=len(cart.items),
            total_quantity=sum(item.quantity for item in cart.items),
        )

    async def add_item(
        self,
        user: Optional[UserDTO],
        raw_guest_token: Optional[str],
        data: CartItemCreateDTO,
        locale: Language = DEFAULT_LOCALE,
        country_code: Optional[str] = None,
    ) -> Tuple[CartResponseDTO, Optional[str]]:
        # Строго валидируем до создания/модификации корзины
        resolved_preview = await self.pricing_service.validate_create_dto(data=data, locale=locale)

        fields, extra_ids, config_hash = _build_item_fields(
            data,
            resolved_length_m=resolved_preview.length_m,
        )
        existing_cart = await self._find_cart(user=user, raw_guest_token=raw_guest_token, include_items=True)

        will_be_urgent = (existing_cart.is_urgent if existing_cart is not None else False) or (data.is_urgent is True)
        if will_be_urgent:
            setting = await self.pricing_service.get_configurator_setting()
            if setting:
                current_splices = 0
                if existing_cart is not None:
                    current_summary = await self.pricing_service.build_cart_response(
                        cart=existing_cart,
                        locale=locale,
                        is_guest=user is None,
                    )
                    current_splices = current_summary.total_splices
                projected_splices = current_splices + resolved_preview.splices_count
                if projected_splices > setting.urgent_max_splices:
                    raise CartValidationError(
                        f"Urgent processing exceeds maximum allowed splices ({setting.urgent_max_splices}), "
                        f"requested {projected_splices}."
                    )

        new_guest_token: Optional[str] = None
        if existing_cart is not None:
            cart = existing_cart
        else:
            cart, new_guest_token = await self._get_or_create_cart(user=user, raw_guest_token=raw_guest_token)

        existing_item = await self.cart_item_repo.get_by_cart_and_hash(cart.id, config_hash)
        try:
            if existing_item is not None:
                new_qty = existing_item.quantity + data.quantity
                if new_qty > MAX_QUANTITY_PER_ITEM:
                    raise CartLimitExceeded(
                        f"Quantity cannot exceed {MAX_QUANTITY_PER_ITEM} per cart item."
                    )
                await self.cart_item_repo.update_quantity(existing_item.id, new_qty)
            else:
                if len(cart.items or []) >= MAX_CART_ITEMS:
                    raise CartLimitExceeded(f"Cart cannot contain more than {MAX_CART_ITEMS} distinct items.")
                created_item = self.cart_item_repo.create_item(
                    {
                        "cart_id": cart.id,
                        "quantity": data.quantity,
                        "config_hash": config_hash,
                        **fields,
                    }
                )
                await self.session_db.flush()
                if extra_ids:
                    self.cart_item_repo.add_extras(created_item.id, extra_ids)

            cart_updates = {}
            if data.is_urgent is True and not cart.is_urgent:
                cart_updates["is_urgent"] = True
            if user is None:
                cart_updates["expires_at"] = self._guest_expires_at()
            if cart_updates:
                await self.cart_repo.update_cart(cart.id, cart_updates)

            await self.session_db.commit()
        except (CartLimitExceeded, CartValidationError):
            await self.session_db.rollback()
            raise
        except IntegrityError as e:
            await self.session_db.rollback()
            raise CartValidationError("Failed to add item due to concurrent cart update. Please retry.") from e
        except Exception as e:
            await self.session_db.rollback()
            raise ServiceException(str(e)) from e

        refreshed = await self.cart_repo.get_by_id_with_items(cart.id)
        response = await self.pricing_service.build_cart_response(
            cart=refreshed,
            locale=locale,
            is_guest=user is None,
            country_code=self._effective_country_code(user, country_code),
        )
        return response, new_guest_token

    async def update_item_quantity(
        self,
        user: Optional[UserDTO],
        raw_guest_token: Optional[str],
        item_id: int,
        data: CartItemUpdateDTO,
        locale: Language = DEFAULT_LOCALE,
        country_code: Optional[str] = None,
    ) -> CartResponseDTO:
        cart = await self._find_cart(user=user, raw_guest_token=raw_guest_token, include_items=True)
        if cart is None:
            raise CartItemNotFound(f"Cart item #{item_id} not found")

        item = await self.cart_item_repo.get_by_id_and_cart(item_id=item_id, cart_id=cart.id)
        if item is None:
            raise CartItemNotFound(f"Cart item #{item_id} not found")

        if cart.is_urgent:
            setting = await self.pricing_service.get_configurator_setting()
            if setting:
                current_summary = await self.pricing_service.build_cart_response(
                    cart=cart,
                    locale=locale,
                    is_guest=user is None,
                )
                current_item = next((i for i in current_summary.items if i.id == item.id), None)
                if current_item and current_item.is_available and item.quantity > 0:
                    per_unit = current_item.splices_count // item.quantity
                    projected = current_summary.total_splices - current_item.splices_count + (per_unit * data.quantity)
                    if projected > setting.urgent_max_splices:
                        raise CartValidationError(
                            f"Urgent processing exceeds maximum allowed splices ({setting.urgent_max_splices}), "
                            f"requested {projected}."
                        )

        try:
            await self.cart_item_repo.update_quantity(item.id, data.quantity)
            if user is None:
                await self.cart_repo.update_cart(cart.id, {"expires_at": self._guest_expires_at()})
            await self.session_db.commit()
        except Exception as e:
            await self.session_db.rollback()
            raise ServiceException(str(e)) from e

        refreshed = await self.cart_repo.get_by_id_with_items(cart.id)
        return await self.pricing_service.build_cart_response(
            cart=refreshed,
            locale=locale,
            is_guest=user is None,
            country_code=self._effective_country_code(user, country_code),
        )

    async def update_cart(
        self,
        user: Optional[UserDTO],
        raw_guest_token: Optional[str],
        data: CartUpdateDTO,
        locale: Language = DEFAULT_LOCALE,
        country_code: Optional[str] = None,
    ) -> Tuple[CartResponseDTO, Optional[str]]:
        cart, new_guest_token = await self._get_or_create_cart(user=user, raw_guest_token=raw_guest_token)

        if data.is_urgent:
            await self._validate_urgent_splices_for_cart(cart=cart, locale=locale)

        try:
            updates = {"is_urgent": data.is_urgent}
            if user is None:
                updates["expires_at"] = self._guest_expires_at()
            await self.cart_repo.update_cart(cart.id, updates)
            await self.session_db.commit()
        except Exception as e:
            await self.session_db.rollback()
            raise ServiceException(str(e)) from e

        refreshed = await self.cart_repo.get_by_id_with_items(cart.id)
        response = await self.pricing_service.build_cart_response(
            cart=refreshed,
            locale=locale,
            is_guest=user is None,
            country_code=self._effective_country_code(user, country_code),
        )
        return response, new_guest_token

    async def remove_item(
        self,
        user: Optional[UserDTO],
        raw_guest_token: Optional[str],
        item_id: int,
        locale: Language = DEFAULT_LOCALE,
        country_code: Optional[str] = None,
    ) -> CartResponseDTO:
        cart = await self._find_cart(user=user, raw_guest_token=raw_guest_token, include_items=False)
        if cart is None:
            raise CartItemNotFound(f"Cart item #{item_id} not found")

        item = await self.cart_item_repo.get_by_id_and_cart(item_id=item_id, cart_id=cart.id)
        if item is None:
            raise CartItemNotFound(f"Cart item #{item_id} not found")

        try:
            await self.cart_item_repo.delete_item(item.id)
            if user is None:
                await self.cart_repo.update_cart(cart.id, {"expires_at": self._guest_expires_at()})
            await self.session_db.commit()
        except Exception as e:
            await self.session_db.rollback()
            raise ServiceException(str(e)) from e

        refreshed = await self.cart_repo.get_by_id_with_items(cart.id)
        return await self.pricing_service.build_cart_response(
            cart=refreshed,
            locale=locale,
            is_guest=user is None,
            country_code=self._effective_country_code(user, country_code),
        )

    async def clear_cart(
        self,
        user: Optional[UserDTO],
        raw_guest_token: Optional[str],
        locale: Language = DEFAULT_LOCALE,
        country_code: Optional[str] = None,
    ) -> CartResponseDTO:
        cart = await self._find_cart(user=user, raw_guest_token=raw_guest_token, include_items=False)
        if cart is None:
            return await self.pricing_service.build_cart_response(
                cart=None,
                locale=locale,
                is_guest=user is None,
                country_code=self._effective_country_code(user, country_code),
            )

        try:
            await self.cart_item_repo.delete_by_cart_id(cart.id)
            updates = {"is_urgent": False}
            if user is None:
                updates["expires_at"] = self._guest_expires_at()
            await self.cart_repo.update_cart(cart.id, updates)
            await self.session_db.commit()
        except Exception as e:
            await self.session_db.rollback()
            raise ServiceException(str(e)) from e

        refreshed = await self.cart_repo.get_by_id_with_items(cart.id)
        return await self.pricing_service.build_cart_response(
            cart=refreshed,
            locale=locale,
            is_guest=user is None,
            country_code=self._effective_country_code(user, country_code),
        )

    async def merge_cart(
        self,
        user: UserDTO,
        raw_guest_token: Optional[str],
        data: CartMergeRequestDTO,
        locale: Language = DEFAULT_LOCALE,
        country_code: Optional[str] = None,
    ) -> CartMergeResponseDTO:
        """
        Переносит позиции из гостевой корзины (по cookie/header) и/или опционального
        списка items[] в корзину авторизованного пользователя в одной транзакции.
        """
        user_cart, _ = await self._get_or_create_cart(user=user, raw_guest_token=None)
        guest_cart: Optional[Cart] = None
        if raw_guest_token:
            guest_cart = await self.cart_repo.get_by_guest_token_hash(
                hash_guest_token(raw_guest_token),
                include_items=True,
            )

        merged_count = 0
        skipped: List[CartMergeSkippedItemDTO] = []
        warnings: List[str] = []
        requested_urgent = user_cart.is_urgent or (bool(guest_cart.is_urgent) if guest_cart else False)

        existing_by_hash = {item.config_hash: item for item in (user_cart.items or [])}

        try:
            # 1. Перенос позиций из серверной гостевой корзины
            if guest_cart is not None and guest_cart.id != user_cart.id:
                for g_item in list(guest_cart.items or []):
                    extra_ids = [e.extra_id for e in (g_item.extras or [])]
                    target = existing_by_hash.get(g_item.config_hash)
                    if target is not None:
                        combined = target.quantity + g_item.quantity
                        if combined > MAX_QUANTITY_PER_ITEM:
                            combined = MAX_QUANTITY_PER_ITEM
                            warnings.append(
                                f"Quantity for item #{target.id} was capped at {MAX_QUANTITY_PER_ITEM}."
                            )
                        await self.cart_item_repo.update_quantity(target.id, combined)
                        target.quantity = combined
                        merged_count += 1
                    elif len(existing_by_hash) >= MAX_CART_ITEMS:
                        skipped.append(
                            CartMergeSkippedItemDTO(
                                item_type=g_item.item_type.value,
                                reason=f"Cart item limit ({MAX_CART_ITEMS}) reached",
                            )
                        )
                    else:
                        created = self.cart_item_repo.create_item(
                            {
                                "cart_id": user_cart.id,
                                "item_type": g_item.item_type,
                                "quantity": g_item.quantity,
                                "config_hash": g_item.config_hash,
                                "product_id": g_item.product_id,
                                "variant_id": g_item.variant_id,
                                "color_id": g_item.color_id,
                                "length_m": g_item.length_m,
                                "diameter_mm": g_item.diameter_mm,
                                "end_a_type_id": g_item.end_a_type_id,
                                "end_a_eye_size_cm": g_item.end_a_eye_size_cm,
                                "end_b_type_id": g_item.end_b_type_id,
                                "end_b_eye_size_cm": g_item.end_b_eye_size_cm,
                                "splice_type_id": g_item.splice_type_id,
                                "splice_material_id": g_item.splice_material_id,
                                "eye_size_cm": g_item.eye_size_cm,
                            }
                        )
                        await self.session_db.flush()
                        if extra_ids:
                            self.cart_item_repo.add_extras(created.id, extra_ids)
                        existing_by_hash[g_item.config_hash] = created
                        merged_count += 1

                await self.cart_repo.delete_cart(guest_cart.id)

            # 2. Опциональный перенос позиций из request body (localStorage fallback)
            for dto in data.items:
                try:
                    resolved_preview = await self.pricing_service.validate_create_dto(data=dto, locale=locale)
                except CartValidationError as exc:
                    skipped.append(
                        CartMergeSkippedItemDTO(item_type=dto.item_type.value, reason=str(exc))
                    )
                    continue

                if dto.is_urgent is True:
                    requested_urgent = True

                fields, extra_ids, config_hash = _build_item_fields(
                    dto,
                    resolved_length_m=resolved_preview.length_m,
                )
                target = existing_by_hash.get(config_hash)
                if target is not None:
                    combined = target.quantity + dto.quantity
                    if combined > MAX_QUANTITY_PER_ITEM:
                        combined = MAX_QUANTITY_PER_ITEM
                        warnings.append(
                            f"Quantity for item #{target.id} was capped at {MAX_QUANTITY_PER_ITEM}."
                        )
                    await self.cart_item_repo.update_quantity(target.id, combined)
                    target.quantity = combined
                    merged_count += 1
                elif len(existing_by_hash) >= MAX_CART_ITEMS:
                    skipped.append(
                        CartMergeSkippedItemDTO(
                            item_type=dto.item_type.value,
                            reason=f"Cart item limit ({MAX_CART_ITEMS}) reached",
                        )
                    )
                else:
                    created = self.cart_item_repo.create_item(
                        {
                            "cart_id": user_cart.id,
                            "quantity": dto.quantity,
                            "config_hash": config_hash,
                            **fields,
                        }
                    )
                    await self.session_db.flush()
                    if extra_ids:
                        self.cart_item_repo.add_extras(created.id, extra_ids)
                    existing_by_hash[config_hash] = created
                    merged_count += 1

            # 3. Проверяем лимит срочности для объединённой корзины
            await self.session_db.flush()
            reloaded = await self.cart_repo.get_by_id_with_items(user_cart.id)
            next_urgent = False
            if requested_urgent and reloaded is not None:
                preview = await self.pricing_service.build_cart_response(
                    cart=reloaded,
                    locale=locale,
                    is_guest=False,
                )
                if preview.urgent_max_splices is not None and preview.total_splices > preview.urgent_max_splices:
                    next_urgent = False
                    warnings.append(
                        f"Urgent processing was turned off because the merged cart has "
                        f"{preview.total_splices} splices (max {preview.urgent_max_splices})."
                    )
                else:
                    next_urgent = True

            await self.cart_repo.update_cart(user_cart.id, {"is_urgent": next_urgent})
            await self.session_db.commit()
        except Exception as e:
            await self.session_db.rollback()
            raise ServiceException(str(e)) from e

        final_cart = await self.cart_repo.get_by_id_with_items(user_cart.id)
        summary = await self.pricing_service.build_cart_response(
            cart=final_cart,
            locale=locale,
            is_guest=False,
            country_code=self._effective_country_code(user, country_code),
        )
        return CartMergeResponseDTO(
            **summary.model_dump(),
            merged_count=merged_count,
            skipped_items=skipped,
            warnings=warnings,
        )

    async def delete_expired_guest_carts(self) -> int:
        try:
            deleted_count = await self.cart_repo.delete_expired_guest_carts()
            await self.session_db.commit()
            return deleted_count
        except Exception as e:
            await self.session_db.rollback()
            raise ServiceException(str(e)) from e
