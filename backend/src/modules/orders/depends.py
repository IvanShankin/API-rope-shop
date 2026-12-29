from fastapi import Depends
from sqlalchemy.ext.asyncio import AsyncSession

from src.core.database.database import get_db
from src.modules.cart.depends import get_cart_pricing_service
from src.modules.cart.pricing_service import CartPricingService
from src.modules.cart.repository import CartItemRepository, CartRepository
from src.modules.orders.repository import OrderRepository
from src.modules.orders.service import OrderService
from src.modules.settings.depends import get_settings_service
from src.modules.settings.service import SettingsService


def get_order_service(
    session: AsyncSession = Depends(get_db),
    pricing_service: CartPricingService = Depends(get_cart_pricing_service),
    settings_service: SettingsService = Depends(get_settings_service),
) -> OrderService:
    return OrderService(
        order_repo=OrderRepository(session=session),
        cart_repo=CartRepository(session=session),
        cart_item_repo=CartItemRepository(session=session),
        pricing_service=pricing_service,
        settings_service=settings_service,
        session_db=session,
    )
