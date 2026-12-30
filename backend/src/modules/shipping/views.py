from typing import List

from fastapi import APIRouter, Depends, Request, Response
from starlette import status

from src.core.rate_limit import limiter
from src.modules.check_permission.depends import get_current_admin
from src.modules.shipping.depends import get_shipping_service
from src.modules.shipping.models_dto import (
    ShippingCalculateRequestDTO,
    ShippingCalculateResponseDTO,
    ShippingRateCreateRequestDTO,
    ShippingRateResponseDTO,
    ShippingRateUpdateRequestDTO,
    ShippingTariffsPublicResponseDTO,
    ShippingZoneCountriesUpdateRequestDTO,
    ShippingZoneCreateRequestDTO,
    ShippingZoneRatesBulkRequestDTO,
    ShippingZoneResponseDTO,
    ShippingZoneUpdateRequestDTO,
)
from src.modules.shipping.service import ShippingService
from src.modules.users.models_dto import UserDTO

router = APIRouter(prefix="/shipping", tags=["Shipping"])


# ==================== Публичные эндпоинты ====================


@router.get(
    "/tariffs",
    response_model=ShippingTariffsPublicResponseDTO,
    status_code=status.HTTP_200_OK,
)
@limiter.limit("60/minute")
async def get_public_tariffs(
    request: Request,
    service: ShippingService = Depends(get_shipping_service),
):
    """Актуальная таблица тарифов DHL, зон доставки и порогов бесплатной доставки."""
    return await service.get_public_tariffs()


@router.post(
    "/calculate",
    response_model=ShippingCalculateResponseDTO,
    status_code=status.HTTP_200_OK,
)
@limiter.limit("60/minute")
async def calculate_shipping(
    request: Request,
    data: ShippingCalculateRequestDTO,
    service: ShippingService = Depends(get_shipping_service),
):
    """Предварительный серверный расчёт стоимости доставки DHL по стране, весу и сумме."""
    return await service.calculate_shipping(data=data)


# ==================== Админские эндпоинты ====================


@router.get(
    "/admin/zones",
    response_model=List[ShippingZoneResponseDTO],
    status_code=status.HTTP_200_OK,
)
async def list_zones(
    service: ShippingService = Depends(get_shipping_service),
    admin: UserDTO = Depends(get_current_admin),
):
    return await service.list_zones()


@router.get(
    "/admin/zones/{zone_id}",
    response_model=ShippingZoneResponseDTO,
    status_code=status.HTTP_200_OK,
)
async def get_zone(
    zone_id: int,
    service: ShippingService = Depends(get_shipping_service),
    admin: UserDTO = Depends(get_current_admin),
):
    return await service.get_zone(zone_id=zone_id)


@router.post(
    "/admin/zones",
    response_model=ShippingZoneResponseDTO,
    status_code=status.HTTP_201_CREATED,
)
async def create_zone(
    data: ShippingZoneCreateRequestDTO,
    service: ShippingService = Depends(get_shipping_service),
    admin: UserDTO = Depends(get_current_admin),
):
    return await service.create_zone(data=data)


@router.patch(
    "/admin/zones/{zone_id}",
    response_model=ShippingZoneResponseDTO,
    status_code=status.HTTP_200_OK,
)
async def update_zone(
    zone_id: int,
    data: ShippingZoneUpdateRequestDTO,
    service: ShippingService = Depends(get_shipping_service),
    admin: UserDTO = Depends(get_current_admin),
):
    return await service.update_zone(zone_id=zone_id, data=data)


@router.delete(
    "/admin/zones/{zone_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
async def delete_zone(
    zone_id: int,
    service: ShippingService = Depends(get_shipping_service),
    admin: UserDTO = Depends(get_current_admin),
):
    await service.delete_zone(zone_id=zone_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.put(
    "/admin/zones/{zone_id}/countries",
    response_model=ShippingZoneResponseDTO,
    status_code=status.HTTP_200_OK,
)
async def replace_zone_countries(
    zone_id: int,
    data: ShippingZoneCountriesUpdateRequestDTO,
    service: ShippingService = Depends(get_shipping_service),
    admin: UserDTO = Depends(get_current_admin),
):
    return await service.replace_zone_countries(zone_id=zone_id, data=data)


@router.post(
    "/admin/zones/{zone_id}/rates",
    response_model=ShippingRateResponseDTO,
    status_code=status.HTTP_201_CREATED,
)
async def create_rate(
    zone_id: int,
    data: ShippingRateCreateRequestDTO,
    service: ShippingService = Depends(get_shipping_service),
    admin: UserDTO = Depends(get_current_admin),
):
    return await service.create_rate(zone_id=zone_id, data=data)


@router.put(
    "/admin/zones/{zone_id}/rates",
    response_model=ShippingZoneResponseDTO,
    status_code=status.HTTP_200_OK,
)
async def bulk_replace_rates(
    zone_id: int,
    data: ShippingZoneRatesBulkRequestDTO,
    service: ShippingService = Depends(get_shipping_service),
    admin: UserDTO = Depends(get_current_admin),
):
    return await service.bulk_replace_rates(zone_id=zone_id, data=data)


@router.patch(
    "/admin/rates/{rate_id}",
    response_model=ShippingRateResponseDTO,
    status_code=status.HTTP_200_OK,
)
async def update_rate(
    rate_id: int,
    data: ShippingRateUpdateRequestDTO,
    service: ShippingService = Depends(get_shipping_service),
    admin: UserDTO = Depends(get_current_admin),
):
    return await service.update_rate(rate_id=rate_id, data=data)


@router.delete(
    "/admin/rates/{rate_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
async def delete_rate(
    rate_id: int,
    service: ShippingService = Depends(get_shipping_service),
    admin: UserDTO = Depends(get_current_admin),
):
    await service.delete_rate(rate_id=rate_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
