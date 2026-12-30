from fastapi import APIRouter, Depends, Request
from starlette import status

from src.core.rate_limit import limiter
from src.modules.auth.depends import get_current_user
from src.modules.users.depends import get_user_service
from src.modules.users.models_dto import (
    ChangePasswordDTO,
    ChangePasswordResponse,
    UpdateUserProfileRequestDTO,
    UserDTO,
    UserResponse,
)
from src.modules.users.service import UsersService

router = APIRouter(prefix="/users", tags=["Users"])


@router.get("/me", response_model=UserResponse, status_code=status.HTTP_200_OK)
async def get_me(user: UserDTO = Depends(get_current_user)):
    return user


@router.patch("/me", response_model=UserResponse, status_code=status.HTTP_200_OK)
async def update_me(
    data: UpdateUserProfileRequestDTO,
    current_user: UserDTO = Depends(get_current_user),
    service: UsersService = Depends(get_user_service),
):
    """Обновление профиля, адреса доставки и B2B-реквизитов текущего пользователя."""
    return await service.update_profile(user_id=current_user.id, data=data)


@router.post(
    "/change-password",
    response_model=ChangePasswordResponse,
    status_code=status.HTTP_200_OK,
)
@limiter.limit("10/minute")
async def change_password(
    request: Request,
    data: ChangePasswordDTO,
    current_user: UserDTO = Depends(get_current_user),
    service: UsersService = Depends(get_user_service),
):
    """Смена пароля текущего пользователя."""
    await service.change_password(user_id=current_user.id, data=data)
    return ChangePasswordResponse()
