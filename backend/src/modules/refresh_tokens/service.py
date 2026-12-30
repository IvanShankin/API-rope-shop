import secrets
import uuid
from datetime import datetime, timedelta, UTC
from typing import Callable, Awaitable, List, Optional

from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from src.core.config import Config
from src.modules.base.exception import ServiceException
from src.modules.refresh_tokens.models import RefreshToken
from src.modules.refresh_tokens.models_dto import RefreshTokenDTO, CreateRefreshTokenDTO
from src.modules.refresh_tokens.repository import RefreshTokenRepository, hash_refresh_token


class RefreshTokensService:

    def __init__(
        self,
        token_repo: RefreshTokenRepository,
        session_db: AsyncSession,
        config: Config,
    ):
        self.token_repo = token_repo
        self.session_db = session_db
        self.config = config

    def _generate_unique_token(self) -> str:
        return secrets.token_urlsafe(64)

    def _generate_expires_at(self) -> datetime:
        return datetime.now(UTC) + timedelta(
            days=self.config.tokens.refresh_token_expire_days
        )

    async def _execute_with_retry(
        self,
        operation: Callable[[], Awaitable[RefreshToken | None]],
        *,
        raw_token_override: Optional[str] = None,
    ) -> RefreshTokenDTO | None:
        for _ in range(5):
            try:
                token_orm = await operation()

                await self.session_db.commit()

                if token_orm:
                    await self.session_db.refresh(token_orm)
                    dto = RefreshTokenDTO.model_validate(token_orm)
                    if raw_token_override is not None:
                        return dto.model_copy(update={"token": raw_token_override})
                    return dto

                return None

            except IntegrityError:
                await self.session_db.rollback()

        raise ServiceException("Failed to generate token")

    async def create_token(
        self,
        user_id: int,
        *,
        family_id: Optional[str] = None,
    ) -> RefreshTokenDTO | None:
        effective_family_id = family_id or uuid.uuid4().hex
        for _ in range(5):
            raw_token = self._generate_unique_token()
            token_hash = hash_refresh_token(raw_token)
            try:
                token_orm = await self.token_repo.add_token(
                    data=CreateRefreshTokenDTO(
                        user_id=user_id,
                        token=token_hash,
                        family_id=effective_family_id,
                        expires_at=self._generate_expires_at(),
                    )
                )
                await self.session_db.commit()
                if token_orm:
                    await self.session_db.refresh(token_orm)
                    return RefreshTokenDTO.model_validate(token_orm).model_copy(
                        update={"token": raw_token}
                    )
                return None
            except IntegrityError:
                await self.session_db.rollback()
        raise ServiceException("Failed to generate token")

    async def revoke_if_active(self, refresh_token: str) -> RefreshTokenDTO | None:
        """Atomically revokes an active refresh token. Does NOT commit caller transaction."""
        token = await self.token_repo.revoke_if_active(hash_refresh_token(refresh_token))
        return RefreshTokenDTO.model_validate(token) if token else None

    async def revoke_family(self, family_id: str) -> int:
        count = await self.token_repo.revoke_family(family_id)
        await self.session_db.commit()
        return count

    async def set_is_revoked(self, refresh_token: str) -> RefreshTokenDTO | None:
        """
        Не сохраняет данные!
        :return: Вернёт токен если есть что обновить.
        """
        token = await self.token_repo.set_is_revoked(hash_refresh_token(refresh_token))
        return RefreshTokenDTO.model_validate(token) if token else None

    async def update_token(self, old_token: str) -> RefreshTokenDTO | None:
        old_hash = hash_refresh_token(old_token)
        for _ in range(5):
            raw_token = self._generate_unique_token()
            new_hash = hash_refresh_token(raw_token)
            try:
                token_orm = await self.token_repo.update_refresh_token(
                    old_token_hash=old_hash,
                    new_token_hash=new_hash,
                    expires_at=self._generate_expires_at(),
                )
                await self.session_db.commit()
                if token_orm:
                    await self.session_db.refresh(token_orm)
                    return RefreshTokenDTO.model_validate(token_orm).model_copy(
                        update={"token": raw_token}
                    )
                return None
            except IntegrityError:
                await self.session_db.rollback()
        raise ServiceException("Failed to generate token")

    async def get_token(self, refresh_token: str) -> RefreshTokenDTO | None:
        token = await self.token_repo.get_token(hash_refresh_token(refresh_token))
        return RefreshTokenDTO.model_validate(token) if token else None

    async def validate_refresh_token(self, refresh_token: str) -> RefreshToken | None:
        """
        :return RefreshToken | None: запись токена если он действителен
        """
        return await self.token_repo.validate_refresh_token(hash_refresh_token(refresh_token))

    async def delete_token(self, token: str, *, user_id: Optional[int] = None) -> RefreshTokenDTO | None:
        result = await self.token_repo.delete_token(
            hash_refresh_token(token),
            user_id=user_id,
        )

        if result:
            await self.session_db.commit()
            return RefreshTokenDTO.model_validate(result)

        return None

    async def delete_expires_tokens(self) -> List[RefreshTokenDTO]:
        tokens = await self.token_repo.delete_expires_tokens()
        await self.session_db.commit()
        return [RefreshTokenDTO.model_validate(token) for token in tokens]