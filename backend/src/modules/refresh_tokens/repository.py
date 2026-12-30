import hashlib
from datetime import datetime, UTC
from typing import List, Optional

from sqlalchemy import delete, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from src.modules.base.repository_model import BaseRepository
from src.modules.refresh_tokens.models import RefreshToken
from src.modules.refresh_tokens.models_dto import CreateRefreshTokenDTO


def hash_refresh_token(raw_token: str) -> str:
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()


class RefreshTokenRepository(BaseRepository):

    def __init__(self, session: AsyncSession,):
        super().__init__(
            session,
            RefreshToken,
        )

    async def add_token(
        self,
        data: CreateRefreshTokenDTO,
    ) -> RefreshToken:
        return self.add(data)

    async def get_token(self, token_hash: str) -> RefreshToken | None:
        result_db = await self.session.execute(
            select(RefreshToken)
            .where(RefreshToken.token == token_hash)
        )
        return result_db.scalar_one_or_none()

    async def validate_refresh_token(self, token_hash: str) -> RefreshToken | None:
        """
        :return RefreshToken | None: запись токена если он действителен
        """
        result = await self.session.execute(
            select(RefreshToken)
            .where(RefreshToken.token == token_hash)
            .where(RefreshToken.expires_at >= datetime.now(UTC))
            .where(RefreshToken.is_revoked.is_(False))
        )
        db_token = result.scalar_one_or_none()
        return db_token

    async def revoke_if_active(self, token_hash: str) -> RefreshToken | None:
        """Atomically marks an active, unexpired refresh token as revoked (prevents TOCTOU rotation races)."""
        result = await self.session.execute(
            update(RefreshToken)
            .where(
                RefreshToken.token == token_hash,
                RefreshToken.is_revoked.is_(False),
                RefreshToken.expires_at >= datetime.now(UTC),
            )
            .values(is_revoked=True)
            .returning(RefreshToken)
        )
        return result.scalar_one_or_none()

    async def revoke_family(self, family_id: str) -> int:
        result = await self.session.execute(
            update(RefreshToken)
            .where(RefreshToken.family_id == family_id)
            .values(is_revoked=True)
        )
        return int(result.rowcount or 0)

    async def set_is_revoked(self, token_hash: str) -> RefreshToken | None:
        result = await self.session.execute(
            update(RefreshToken)
            .where(RefreshToken.token == token_hash)
            .values(is_revoked=True,)
            .returning(RefreshToken)
        )
        db_token = result.scalar_one_or_none()
        return db_token

    async def update_refresh_token(
        self,
        old_token_hash: str,
        new_token_hash: str,
        expires_at: Optional[datetime] = None
    ) -> RefreshToken | None:
        result = await self.session.execute(
            update(RefreshToken)
            .where(RefreshToken.token == old_token_hash)
            .values(
                token=new_token_hash,
                expires_at=expires_at
            )
            .returning(RefreshToken)
        )
        db_token = result.scalar_one_or_none()
        return db_token

    async def delete_expires_tokens(self) -> List[RefreshToken]:
        result_db = await self.session.execute(
            delete(RefreshToken)
            .where(RefreshToken.expires_at < datetime.now(UTC))
            .returning(RefreshToken)
        )
        return result_db.scalars().all()

    async def delete_token(self, token_hash: str, user_id: int | None = None) -> RefreshToken | None:
        stmt = delete(RefreshToken).where(RefreshToken.token == token_hash)
        if user_id is not None:
            stmt = stmt.where(RefreshToken.user_id == user_id)
        result_db = await self.session.execute(stmt.returning(RefreshToken))
        return result_db.scalar_one_or_none()

    async def delete_by_user_id(self, user_id: int) -> List[RefreshToken]:
        result_db = await self.session.execute(
            delete(RefreshToken)
            .where(RefreshToken.user_id == user_id)
            .returning(RefreshToken)
        )
        return list(result_db.scalars().all())
