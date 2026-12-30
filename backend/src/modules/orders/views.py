from datetime import datetime
from typing import Optional

from fastapi import APIRouter, Depends, Query, Request
from starlette import status

from src.core.rate_limit import limiter
from src.modules.auth.depends import get_current_user
from src.modules.base.database_model import Language
from src.modules.check_permission.depends import get_current_admin
from src.modules.orders.depends import get_order_service
from src.modules.orders.models import OrderPaymentStatus, OrderStatus
from src.modules.orders.models_dto import (
    OrderAdminStatusUpdateRequestDTO,
    OrderAdminUpdateRequestDTO,
    OrderCreateRequestDTO,
    OrderListResponseDTO,
    OrderResponseDTO,
    OrderSortBy,
    OrderSortOrder,
)
from src.modules.orders.service import OrderService
from src.modules.users.models_dto import UserDTO

router = APIRouter(prefix="/orders", tags=["Orders"])


# ==================== Клиентские эндпоинты (/account/) ====================


@router.post(
    "",
    response_model=OrderResponseDTO,
    status_code=status.HTTP_201_CREATED,
)
@limiter.limit("20/minute")
async def create_order(
    request: Request,
    data: OrderCreateRequestDTO,
    locale: Optional[Language] = Query(default=None),
    current_user: UserDTO = Depends(get_current_user),
    service: OrderService = Depends(get_order_service),
):
    """Создаёт заказ из текущей корзины авторизованного пользователя и очищает корзину."""
    return await service.create_order_from_cart(
        user=current_user,
        data=data,
        locale=locale,
    )


@router.get(
    "/me",
    response_model=OrderListResponseDTO,
    status_code=status.HTTP_200_OK,
)
async def list_my_orders(
    status_filter: Optional[OrderStatus] = Query(default=None, alias="status"),
    payment_status: Optional[OrderPaymentStatus] = Query(default=None),
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=20, ge=1, le=100),
    current_user: UserDTO = Depends(get_current_user),
    service: OrderService = Depends(get_order_service),
):
    """Список заказов текущего пользователя для личного кабинета /account/."""
    return await service.get_my_orders(
        user=current_user,
        status=status_filter,
        payment_status=payment_status,
        skip=skip,
        limit=limit,
    )


@router.get(
    "/me/{order_id}",
    response_model=OrderResponseDTO,
    status_code=status.HTTP_200_OK,
)
async def get_my_order(
    order_id: int,
    current_user: UserDTO = Depends(get_current_user),
    service: OrderService = Depends(get_order_service),
):
    """Подробная карточка собственного заказа (с адресом мастерской после оплаты и трек-номером DHL)."""
    return await service.get_my_order(user=current_user, order_id=order_id)


# ==================== Админские эндпоинты ====================


@router.get(
    "/admin",
    response_model=OrderListResponseDTO,
    status_code=status.HTTP_200_OK,
)
async def list_orders_admin(
    status_filter: Optional[OrderStatus] = Query(default=None, alias="status"),
    payment_status: Optional[OrderPaymentStatus] = Query(default=None),
    customer_account_type: Optional[str] = Query(default=None, max_length=20),
    is_urgent: Optional[bool] = Query(default=None),
    has_customer_rope: Optional[bool] = Query(default=None),
    order_number: Optional[str] = Query(default=None, max_length=50),
    email: Optional[str] = Query(default=None, max_length=255),
    created_from: Optional[datetime] = Query(default=None),
    created_to: Optional[datetime] = Query(default=None),
    search: Optional[str] = Query(default=None, max_length=200),
    sort_by: OrderSortBy = Query(default=OrderSortBy.CREATED_AT),
    sort_order: OrderSortOrder = Query(default=OrderSortOrder.DESC),
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=50, ge=1, le=100),
    admin: UserDTO = Depends(get_current_admin),
    service: OrderService = Depends(get_order_service),
):
    """Список всех заказов с фильтрами по статусу исполнения, оплате, B2C/B2B и поиском."""
    return await service.list_orders_admin(
        status=status_filter,
        payment_status=payment_status,
        customer_account_type=customer_account_type,
        is_urgent=is_urgent,
        has_customer_rope=has_customer_rope,
        order_number=order_number,
        email=email,
        created_from=created_from,
        created_to=created_to,
        search=search,
        sort_by=sort_by,
        sort_order=sort_order,
        skip=skip,
        limit=limit,
    )


@router.get(
    "/admin/{order_id}",
    response_model=OrderResponseDTO,
    status_code=status.HTTP_200_OK,
)
async def get_order_admin(
    order_id: int,
    admin: UserDTO = Depends(get_current_admin),
    service: OrderService = Depends(get_order_service),
):
    """Полная карточка заказа для администратора."""
    return await service.get_order_admin(order_id=order_id)


@router.patch(
    "/admin/{order_id}",
    response_model=OrderResponseDTO,
    status_code=status.HTTP_200_OK,
)
async def update_order_admin(
    order_id: int,
    data: OrderAdminUpdateRequestDTO,
    admin: UserDTO = Depends(get_current_admin),
    service: OrderService = Depends(get_order_service),
):
    """Обновление заказа администратором (финансовые поля оплаченного заказа защищены — 409)."""
    order_dto, _status_changed = await service.update_order_admin(
        order_id=order_id,
        data=data,
        admin_id=admin.id,
    )
    return order_dto


@router.patch(
    "/admin/{order_id}/status",
    response_model=OrderResponseDTO,
    status_code=status.HTTP_200_OK,
)
async def update_order_status_admin(
    order_id: int,
    data: OrderAdminStatusUpdateRequestDTO,
    admin: UserDTO = Depends(get_current_admin),
    service: OrderService = Depends(get_order_service),
):
    """Смена статуса заказа и опциональное указание трек-номера DHL."""
    order_dto, _status_changed = await service.update_order_status_admin(
        order_id=order_id,
        data=data,
        admin_id=admin.id,
    )
    return order_dto
