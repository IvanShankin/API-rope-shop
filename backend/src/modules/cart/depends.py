from fastapi import Depends
from sqlalchemy.ext.asyncio import AsyncSession

from src.core.database.database import get_db
from src.modules.cart.pricing_service import CartPricingService
from src.modules.cart.repository import CartItemRepository, CartRepository
from src.modules.cart.service import CartService
from src.modules.colors.repository import ColorRepository
from src.modules.configurator_extra.repository import ConfiguratorExtraRepository
from src.modules.configurator_setting.repository import ConfiguratorSettingRepository
from src.modules.products.repository import ProductRepository
from src.modules.rope_products.repository import (
    ProductVariantRepository,
    RopeProductRepository,
)
from src.modules.shipping.depends import get_shipping_service
from src.modules.shipping.service import ShippingService
from src.modules.splice_materials.repository import SpliceMaterialRepository
from src.modules.splice_prices.repository import SplicePriceRuleRepository
from src.modules.splice_types.repository import SpliceTypeRepository


def get_cart_pricing_service(
    session: AsyncSession = Depends(get_db),
    shipping_service: ShippingService = Depends(get_shipping_service),
) -> CartPricingService:
    return CartPricingService(
        product_repo=ProductRepository(session=session),
        rope_product_repo=RopeProductRepository(session=session),
        variant_repo=ProductVariantRepository(session=session),
        color_repo=ColorRepository(session=session),
        splice_type_repo=SpliceTypeRepository(session=session),
        splice_material_repo=SpliceMaterialRepository(session=session),
        splice_price_repo=SplicePriceRuleRepository(session=session),
        extra_repo=ConfiguratorExtraRepository(session=session),
        configurator_setting_repo=ConfiguratorSettingRepository(session=session),
        shipping_service=shipping_service,
    )


def get_cart_service(
    session: AsyncSession = Depends(get_db),
    pricing_service: CartPricingService = Depends(get_cart_pricing_service),
) -> CartService:
    return CartService(
        cart_repo=CartRepository(session=session),
        cart_item_repo=CartItemRepository(session=session),
        pricing_service=pricing_service,
        session_db=session,
    )
