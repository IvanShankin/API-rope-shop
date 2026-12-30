import asyncio
from datetime import datetime
from typing import Any

from passlib.context import CryptContext
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from src.modules.base.exception import NoDataForUpdate, ServiceException, ValidationError
from src.modules.refresh_tokens.repository import RefreshTokenRepository
from src.modules.users.exception import (
    IncorrectPassword,
    UserAlreadyExists,
    UserNotFound,
)
from src.modules.users.models import AccountType, UserRole
from src.modules.users.models_dto import (
    ChangePasswordDTO,
    CreateUserDTO,
    RegisterUserRequestDTO,
    UpdateUserProfileRequestDTO,
    UserDTO,
)
from src.modules.users.repository import UsersRepository


class UsersService:

    def __init__(
        self,
        users_repo: UsersRepository,
        cr_context: CryptContext,
        session_db: AsyncSession,
        refresh_token_repo: RefreshTokenRepository | None = None,
    ):
        self.users_repo = users_repo
        self.cr_context = cr_context
        self.session_db = session_db
        self.refresh_token_repo = refresh_token_repo or RefreshTokenRepository(session=session_db)

    def _get_hash_password(self, password: str) -> str:
        """Преобразует пароль в хеш.
        :return: хэш пароля
        """
        if "\x00" in password:
            raise ValidationError("Password cannot contain null bytes.")
        if len(password.encode("utf-8")) > 72:
            raise ValidationError("Password cannot exceed 72 UTF-8 bytes.")
        return self.cr_context.hash(password)

    def verify_password(self, plain_password: str, hashed_password: str) -> bool:
        """Проверяет, совпадает ли пароль с хешем."""
        if not plain_password or "\x00" in plain_password or len(plain_password.encode("utf-8")) > 4096:
            return False
        try:
            return self.cr_context.verify(plain_password, hashed_password)
        except (ValueError, TypeError):
            return False

    async def get_user_by_username_or_email(self, username_or_email: str) -> UserDTO | None:
        result = await self.users_repo.get_user_by_username_or_email(username_or_email)
        return UserDTO.model_validate(result) if result else None

    async def get_user_by_id(self, user_id: int) -> UserDTO | None:
        result = await self.users_repo.get_user_by_id(user_id)
        return UserDTO.model_validate(result) if result else None

    async def get_user_by_email(self, email: str) -> UserDTO | None:
        result = await self.users_repo.get_user_by_email(email)
        return UserDTO.model_validate(result) if result else None

    async def get_user_by_username(self, username: str) -> UserDTO | None:
        result = await self.users_repo.get_user_by_username(username)
        return UserDTO.model_validate(result) if result else None

    async def get_user_by_google_sub(self, google_sub: str) -> UserDTO | None:
        result = await self.users_repo.get_user_by_google_sub(google_sub)
        return UserDTO.model_validate(result) if result else None

    async def create_user(
        self,
        new_user: RegisterUserRequestDTO,
        last_login_at: datetime | None = None,
    ) -> UserDTO:
        """
        :raises UserAlreadyExists:
        """
        normalized_email = str(new_user.email).strip().lower()
        username = (new_user.username.strip() or None) if new_user.username else None

        if await self.users_repo.has_identity_conflict(normalized_email, username):
            raise UserAlreadyExists()

        hashed_password = await asyncio.to_thread(self._get_hash_password, new_user.password)
        is_b2b = new_user.account_type == AccountType.B2B

        try:
            result = await self.users_repo.add_user(
                data=CreateUserDTO(
                    email=normalized_email,
                    username=username,
                    account_type=new_user.account_type,
                    hashed_password=hashed_password,
                    full_name=new_user.full_name,
                    phone=new_user.phone,
                    preferred_language=new_user.preferred_language,
                    company_name=new_user.company_name if is_b2b else None,
                    vat_id=new_user.vat_id if is_b2b else None,
                    company_phone=new_user.company_phone if is_b2b else None,
                    company_website=new_user.company_website if is_b2b else None,
                    company_info=new_user.company_info if is_b2b else None,
                    email_verified=False,
                )
            )
            if last_login_at is not None:
                result.last_login_at = last_login_at
            await self.session_db.commit()
            await self.session_db.refresh(result)
        except IntegrityError as e:
            await self.session_db.rollback()
            raise UserAlreadyExists() from e
        except Exception as e:
            await self.session_db.rollback()
            raise ServiceException(str(e)) from e

        return UserDTO.model_validate(result)

    async def create_google_user(
        self,
        email: str,
        google_sub: str,
        account_type: AccountType = AccountType.B2C,
        full_name: str | None = None,
        preferred_language: str | None = None,
        last_login_at: datetime | None = None,
    ) -> UserDTO:
        """Создаёт нового пользователя на основе подтверждённого Google аккаунта."""
        normalized_email = email.strip().lower()
        safe_account_type = account_type if account_type in (AccountType.B2C, AccountType.B2B) else AccountType.B2C
        try:
            result = await self.users_repo.add_user(
                data=CreateUserDTO(
                    email=normalized_email,
                    username=None,
                    account_type=safe_account_type,
                    hashed_password=None,
                    full_name=full_name[:500] if full_name else None,
                    preferred_language=preferred_language[:100].lower() if preferred_language else None,
                    email_verified=True,
                    google_sub=google_sub,
                )
            )
            if last_login_at is not None:
                result.last_login_at = last_login_at
            await self.session_db.commit()
            await self.session_db.refresh(result)
        except IntegrityError:
            await self.session_db.rollback()
            raise
        except Exception as e:
            await self.session_db.rollback()
            raise ServiceException(str(e)) from e

        return UserDTO.model_validate(result)

    async def update_last_login(self, user_id: int, logged_in_at: datetime) -> None:
        try:
            await self.users_repo.update_last_login(user_id=user_id, logged_in_at=logged_in_at)
            await self.session_db.commit()
        except Exception as e:
            await self.session_db.rollback()
            raise ServiceException(str(e)) from e

    async def update_profile(
        self,
        user_id: int,
        data: UpdateUserProfileRequestDTO,
    ) -> UserDTO:
        """Обновление профиля, адреса доставки и B2B-реквизитов текущего пользователя."""
        user = await self.users_repo.get_user_by_id(user_id)
        if not user:
            raise UserNotFound()

        values: dict[str, Any] = data.model_dump(exclude_unset=True)
        if "account_type" in values and values["account_type"] is None:
            values.pop("account_type")
        if not values:
            raise NoDataForUpdate()

        if "account_type" in values and values["account_type"] is not None:
            if user.role == UserRole.ADMIN or user.account_type == AccountType.OFFICIAL:
                raise ValidationError("Cannot change account type for an administrative or official account")

        try:
            updated = await self.users_repo.update_profile(user_id=user_id, values=values)
            if not updated:
                raise UserNotFound()
            await self.session_db.commit()
            await self.session_db.refresh(updated)
        except (UserNotFound, ValidationError, NoDataForUpdate):
            await self.session_db.rollback()
            raise
        except Exception as e:
            await self.session_db.rollback()
            raise ServiceException(str(e)) from e

        return UserDTO.model_validate(updated)

    async def change_password(
        self,
        user_id: int,
        data: ChangePasswordDTO,
    ) -> None:
        """
        Смена пароля пользователя.
        :raises UserNotFound: если пользователь не найден
        :raises IncorrectPassword: если текущий пароль неверен
        """
        user = await self.users_repo.get_user_by_id(user_id)
        if not user:
            raise UserNotFound()

        password_ok = bool(user.hashed_password) and await asyncio.to_thread(
            self.verify_password, data.current_password, user.hashed_password
        )
        if not password_ok:
            raise IncorrectPassword("Incorrect current password")

        new_hashed_password = await asyncio.to_thread(self._get_hash_password, data.new_password)
        try:
            await self.users_repo.update_password(user_id, new_hashed_password)
            await self.refresh_token_repo.delete_by_user_id(user_id)
            await self.session_db.commit()
        except Exception as e:
            await self.session_db.rollback()
            raise ServiceException("Failed to change password.") from None
