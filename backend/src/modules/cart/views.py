from typing import Optional

from fastapi import APIRouter, Body, Depends, Query, Request, Response
from starlette import status

from src.core.config import Config
from src.core.rate_limit import limiter
from src.modules.auth.depends import get_current_user
from src.modules.base.database_model import DEFAULT_LOCALE, Language
from src.modules.cart.depends import get_cart_service
from src.modules.cart.models_dto import (
    CartCountResponseDTO,
    CartItemCreateDTO,
    CartItemUpdateDTO,
    CartMergeRequestDTO,
    CartMergeResponseDTO,
    CartResponseDTO,
    CartUpdateDTO,
)
from src.modules.cart.service import (
    GUEST_CART_COOKIE_NAME,
    GUEST_CART_HEADER_NAME,
    GUEST_CART_TTL_DAYS,
    CartService,
)
from src.modules.check_permission.depends import get_optional_current_user
from src.modules.depends import get_config
from src.modules.users.models_dto import UserDTO

router = APIRouter(prefix="/cart", tags=["Cart"])


_MAX_GUEST_CART_TOKEN_LENGTH = 128


def _extract_guest_token(request: Request) -> Optional[str]:
    cookie_token = request.cookies.get(GUEST_CART_COOKIE_NAME)
    if cookie_token:
        stripped = cookie_token.strip()
        if stripped and len(stripped) <= _MAX_GUEST_CART_TOKEN_LENGTH:
            return stripped
    header_token = request.headers.get(GUEST_CART_HEADER_NAME)
    if header_token:
        stripped = header_token.strip()
        if stripped and len(stripped) <= _MAX_GUEST_CART_TOKEN_LENGTH:
            return stripped
    return None


def _set_guest_cart_cookie(response: Response, raw_token: str, config: Config) -> None:
    is_prod = config.env.mode.upper() in ("PROD", "PRODUCTION")
    response.set_cookie(
        key=GUEST_CART_COOKIE_NAME,
        value=raw_token,
        max_age=GUEST_CART_TTL_DAYS * 24 * 60 * 60,
        httponly=True,
        samesite="lax",
        secure=is_prod,
        path="/",
    )


def _clear_guest_cart_cookie(response: Response, config: Config) -> None:
    is_prod = config.env.mode.upper() in ("PROD", "PRODUCTION")
    response.delete_cookie(
        key=GUEST_CART_COOKIE_NAME,
        httponly=True,
        samesite="lax",
        secure=is_prod,
        path="/",
    )


@router.get(
    "",
    response_model=CartResponseDTO,
    status_code=status.HTTP_200_OK,
)
async def get_cart(
    request: Request,
    locale: Language = Query(default=DEFAULT_LOCALE),
    country_code: Optional[str] = Query(default=None, min_length=2, max_length=2),
    current_user: Optional[UserDTO] = Depends(get_optional_current_user),
    service: CartService = Depends(get_cart_service),
):
    """Получить корзину с актуальным серверным расчётом цен, веса, срочности, MwSt. и доставки."""
    return await service.get_cart(
        user=current_user,
        raw_guest_token=None if current_user else _extract_guest_token(request),
        locale=locale,
        country_code=country_code,
    )


@router.get(
    "/count",
    response_model=CartCountResponseDTO,
    status_code=status.HTTP_200_OK,
)
async def get_cart_count(
    request: Request,
    current_user: Optional[UserDTO] = Depends(get_optional_current_user),
    service: CartService = Depends(get_cart_service),
):
    """Лёгкий счётчик позиций для шапки сайта (не создаёт корзину в БД для пустого гостя)."""
    return await service.get_count(
        user=current_user,
        raw_guest_token=None if current_user else _extract_guest_token(request),
    )


@router.patch(
    "",
    response_model=CartResponseDTO,
    status_code=status.HTTP_200_OK,
)
@limiter.limit("60/minute")
async def update_cart(
    request: Request,
    response: Response,
    data: CartUpdateDTO,
    locale: Language = Query(default=DEFAULT_LOCALE),
    country_code: Optional[str] = Query(default=None, min_length=2, max_length=2),
    current_user: Optional[UserDTO] = Depends(get_optional_current_user),
    config: Config = Depends(get_config),
    service: CartService = Depends(get_cart_service),
):
    """Обновляет настройки корзины (например, общий переключатель срочности is_urgent)."""
    result, new_guest_token = await service.update_cart(
        user=current_user,
        raw_guest_token=None if current_user else _extract_guest_token(request),
        data=data,
        locale=locale,
        country_code=country_code,
    )
    if new_guest_token:
        _set_guest_cart_cookie(response, new_guest_token, config)
    return result


@router.post(
    "/items",
    response_model=CartResponseDTO,
    status_code=status.HTTP_201_CREATED,
)
@limiter.limit("60/minute")
async def add_cart_item(
    request: Request,
    response: Response,
    data: CartItemCreateDTO,
    locale: Language = Query(default=DEFAULT_LOCALE),
    country_code: Optional[str] = Query(default=None, min_length=2, max_length=2),
    current_user: Optional[UserDTO] = Depends(get_optional_current_user),
    config: Config = Depends(get_config),
    service: CartService = Depends(get_cart_service),
):
    """Добавляет товар каталога, конфигурацию каната или услугу (петли/сращивание) в корзину."""
    result, new_guest_token = await service.add_item(
        user=current_user,
        raw_guest_token=None if current_user else _extract_guest_token(request),
        data=data,
        locale=locale,
        country_code=country_code,
    )
    if new_guest_token:
        _set_guest_cart_cookie(response, new_guest_token, config)
    return result


@router.patch(
    "/items/{item_id}",
    response_model=CartResponseDTO,
    status_code=status.HTTP_200_OK,
)
@limiter.limit("60/minute")
async def update_cart_item(
    request: Request,
    item_id: int,
    data: CartItemUpdateDTO,
    locale: Language = Query(default=DEFAULT_LOCALE),
    country_code: Optional[str] = Query(default=None, min_length=2, max_length=2),
    current_user: Optional[UserDTO] = Depends(get_optional_current_user),
    service: CartService = Depends(get_cart_service),
):
    """Изменяет количество выбранной позиции в корзине владельца."""
    return await service.update_item_quantity(
        user=current_user,
        raw_guest_token=None if current_user else _extract_guest_token(request),
        item_id=item_id,
        data=data,
        locale=locale,
        country_code=country_code,
    )


@router.delete(
    "/items/{item_id}",
    response_model=CartResponseDTO,
    status_code=status.HTTP_200_OK,
)
@limiter.limit("60/minute")
async def delete_cart_item(
    request: Request,
    item_id: int,
    locale: Language = Query(default=DEFAULT_LOCALE),
    country_code: Optional[str] = Query(default=None, min_length=2, max_length=2),
    current_user: Optional[UserDTO] = Depends(get_optional_current_user),
    service: CartService = Depends(get_cart_service),
):
    """Удаляет позицию из корзины владельца."""
    return await service.remove_item(
        user=current_user,
        raw_guest_token=None if current_user else _extract_guest_token(request),
        item_id=item_id,
        locale=locale,
        country_code=country_code,
    )


@router.delete(
    "",
    response_model=CartResponseDTO,
    status_code=status.HTTP_200_OK,
)
@limiter.limit("20/minute")
async def clear_cart(
    request: Request,
    locale: Language = Query(default=DEFAULT_LOCALE),
    country_code: Optional[str] = Query(default=None, min_length=2, max_length=2),
    current_user: Optional[UserDTO] = Depends(get_optional_current_user),
    service: CartService = Depends(get_cart_service),
):
    """Полностью очищает корзину владельца."""
    return await service.clear_cart(
        user=current_user,
        raw_guest_token=None if current_user else _extract_guest_token(request),
        locale=locale,
        country_code=country_code,
    )


@router.post(
    "/merge",
    response_model=CartMergeResponseDTO,
    status_code=status.HTTP_200_OK,
)
@limiter.limit("20/minute")
async def merge_cart(
    request: Request,
    response: Response,
    data: Optional[CartMergeRequestDTO] = Body(default=None),
    locale: Language = Query(default=DEFAULT_LOCALE),
    country_code: Optional[str] = Query(default=None, min_length=2, max_length=2),
    current_user: UserDTO = Depends(get_current_user),
    config: Config = Depends(get_config),
    service: CartService = Depends(get_cart_service),
):
    """Переносит гостевую корзину (cookie/header и/или items[]) в аккаунт пользователя."""
    result = await service.merge_cart(
        user=current_user,
        raw_guest_token=_extract_guest_token(request),
        data=data or CartMergeRequestDTO(),
        locale=locale,
        country_code=country_code,
    )
    _clear_guest_cart_cookie(response, config)
    return result
