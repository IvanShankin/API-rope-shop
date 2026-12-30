from datetime import datetime
from typing import Any

from sqlalchemy import func, or_, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from src.modules.base.repository_model import BaseRepository
from src.modules.users.models import User
from src.modules.users.models_dto import CreateUserDTO


class UsersRepository(BaseRepository):

    def __init__(self, session: AsyncSession):
        super().__init__(session=session, model=User)

    async def add_user(
        self,
        data: CreateUserDTO,
    ) -> User:
        return self.add(data)

    async def get_user_by_id(self, user_id: int) -> User | None:
        return await self.get_by_id(User, user_id)

    async def get_user_by_username_or_email(self, username_or_email: str) -> User | None:
        normalized = username_or_email.strip()
        normalized_lower = normalized.lower()
        result_db = await self.session.execute(
            select(User).where(
                or_(
                    User.username == normalized,
                    func.lower(User.email) == normalized_lower,
                )
            )
        )
        matches = list(result_db.scalars().all())
        if not matches:
            return None
        if len(matches) == 1:
            return matches[0]
        # Защита от 500 MultipleResultsFound при коллизии в уже существующей БД
        email_matches = [u for u in matches if (u.email or "").lower() == normalized_lower]
        if len(email_matches) == 1:
            return email_matches[0]
        return None

    async def has_identity_conflict(self, email: str, username: str | None = None) -> bool:
        normalized_email = email.strip().lower()
        conditions = [
            func.lower(User.email) == normalized_email,
            func.lower(User.username) == normalized_email,
        ]
        if username:
            normalized_username = username.strip().lower()
            conditions.extend(
                [
                    func.lower(User.username) == normalized_username,
                    func.lower(User.email) == normalized_username,
                ]
            )
        result_db = await self.session.execute(
            select(User.id).where(or_(*conditions)).limit(1)
        )
        return result_db.scalar_one_or_none() is not None

    async def get_user_by_email(self, email: str) -> User | None:
        normalized = email.strip().lower()
        result_db = await self.session.execute(
            select(User).where(func.lower(User.email) == normalized)
        )
        return result_db.scalar_one_or_none()

    async def get_user_by_username(self, username: str) -> User | None:
        result_db = await self.session.execute(select(User).where(User.username == username))
        return result_db.scalar_one_or_none()

    async def get_user_by_google_sub(self, google_sub: str) -> User | None:
        result_db = await self.session.execute(
            select(User).where(User.google_sub == google_sub)
        )
        return result_db.scalar_one_or_none()

    async def update_password(self, user_id: int, hashed_password: str) -> None:
        """Обновляет хеш пароля пользователя и инвалидирует старые JWT access-токены."""
        stmt = (
            update(User)
            .where(User.id == user_id)
            .values(
                hashed_password=hashed_password,
                token_version=User.token_version + 1,
            )
            .execution_options(synchronize_session="fetch")
        )
        await self.session.execute(stmt)

    async def update_last_login(self, user_id: int, logged_in_at: datetime) -> None:
        """Обновляет время последнего входа пользователя."""
        stmt = (
            update(User)
            .where(User.id == user_id)
            .values(last_login_at=logged_in_at)
            .execution_options(synchronize_session="fetch")
        )
        await self.session.execute(stmt)

    async def mark_email_verified(self, user_id: int) -> None:
        """Отмечает email пользователя как подтверждённый."""
        stmt = (
            update(User)
            .where(User.id == user_id)
            .values(email_verified=True)
            .execution_options(synchronize_session="fetch")
        )
        await self.session.execute(stmt)

    async def link_google_account(
        self,
        user_id: int,
        google_sub: str,
        reset_password: bool = False,
        logged_in_at: datetime | None = None,
        full_name_if_empty: str | None = None,
    ) -> User | None:
        """Привязывает Google аккаунт (google_sub) к существующему пользователю."""
        values: dict[str, Any] = {
            "google_sub": google_sub,
            "email_verified": True,
        }
        if reset_password:
            values["hashed_password"] = None
            values["token_version"] = User.token_version + 1
        if logged_in_at is not None:
            values["last_login_at"] = logged_in_at

        stmt = (
            update(User)
            .where(User.id == user_id)
            .values(**values)
            .returning(User)
            .execution_options(synchronize_session="fetch")
        )
        result = await self.session.execute(stmt)
        user = result.scalar_one_or_none()
        if user and not user.full_name and full_name_if_empty:
            user.full_name = full_name_if_empty[:500]
            await self.session.flush()
        return user

    async def update_profile(self, user_id: int, values: dict[str, Any]) -> User | None:
        """Обновляет разрешённые поля профиля пользователя."""
        stmt = (
            update(User)
            .where(User.id == user_id)
            .values(**values)
            .returning(User)
            .execution_options(synchronize_session="fetch")
        )
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()
