from datetime import datetime, UTC

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from src.modules.auth.models import PasswordResetToken
from src.modules.base.repository_model import BaseRepository


class PasswordResetTokenRepository(BaseRepository):

    def __init__(self, session: AsyncSession):
        super().__init__(session=session, model=PasswordResetToken)

    async def create_token(
        self,
        user_id: int,
        token_hash: str,
        expires_at: datetime,
    ) -> PasswordResetToken:
        return self.add(
            {
                "user_id": user_id,
                "token_hash": token_hash,
                "expires_at": expires_at,
            }
        )

    async def get_valid_token_by_hash(self, token_hash: str) -> PasswordResetToken | None:
        now = datetime.now(UTC)
        stmt = select(PasswordResetToken).where(
            PasswordResetToken.token_hash == token_hash,
            PasswordResetToken.used_at.is_(None),
            PasswordResetToken.expires_at >= now,
        )
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def mark_used(self, token_id: int, used_at: datetime) -> PasswordResetToken | None:
        stmt = (
            update(PasswordResetToken)
            .where(
                PasswordResetToken.id == token_id,
                PasswordResetToken.used_at.is_(None),
            )
            .values(used_at=used_at)
            .returning(PasswordResetToken)
        )
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def invalidate_user_tokens(self, user_id: int, used_at: datetime) -> None:
        stmt = (
            update(PasswordResetToken)
            .where(
                PasswordResetToken.user_id == user_id,
                PasswordResetToken.used_at.is_(None),
            )
            .values(used_at=used_at)
        )
        await self.session.execute(stmt)
