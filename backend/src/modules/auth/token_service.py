import logging
import uuid
from datetime import timedelta, UTC, datetime
from typing import Any, Dict, Optional

from jose import jwt, JWTError

from src.core.config import Config
from src.core.redis import AsyncRedisProtocol
from src.modules.auth.exception import InvalidJWTToken, UserInactive
from src.modules.auth.models_dto import TokenResponse, LogoutResponse
from src.modules.refresh_tokens.exception import RefreshTokenNotFound
from src.modules.refresh_tokens.service import RefreshTokensService
from src.modules.users.service import UsersService

logger = logging.getLogger(__name__)

JWT_ISSUER = "rope-pro-line-api"
JWT_AUDIENCE = "rope-pro-line-client"
JWT_TYPE_ACCESS = "access"
_JWT_DENY_PREFIX = "auth:jwt_deny:"


class TokenService:

    def __init__(
        self,
        config: Config,
        users_service: UsersService,
        refresh_token_service: RefreshTokensService,
        redis: AsyncRedisProtocol | None = None,
    ):
        self.config = config
        self.users_service = users_service
        self.refresh_token_service = refresh_token_service
        self.redis = redis

    def _get_secret_key(self) -> str:
        secret_key = (self.config.env.secret_key or "").strip()
        if not secret_key:
            raise ValueError("SECRET_KEY must not be empty")
        return secret_key

    def _encode_access_token(
        self,
        to_encode: dict,
    ) -> str:
        """
        :param to_encode: Данные для кодирования
        """

        return jwt.encode(
            to_encode,
            self._get_secret_key(),
            algorithm=self.config.tokens.algorithm
        )

    def decode_access_token_claims(self, token: str) -> Dict[str, Any]:
        """Decodes and validates an access JWT including typ/iss/aud/exp claims."""
        secret_key = self._get_secret_key()

        try:
            payload = jwt.decode(
                token,
                secret_key,
                algorithms=[self.config.tokens.algorithm],
                audience=JWT_AUDIENCE,
                issuer=JWT_ISSUER,
                options={
                    "verify_exp": True,
                    "verify_aud": True,
                    "verify_iss": True,
                    "require_exp": True,
                    "require_sub": True,
                },
            )
            if payload.get("typ") != JWT_TYPE_ACCESS:
                raise InvalidJWTToken()

            sub = payload.get("sub")
            try:
                user_id = int(sub)
            except (ValueError, TypeError) as e:
                raise InvalidJWTToken() from e

            tv_raw = payload.get("tv")
            try:
                token_version = int(tv_raw) if tv_raw is not None else None
            except (ValueError, TypeError) as e:
                raise InvalidJWTToken() from e

            return {
                "user_id": user_id,
                "token_version": token_version,
                "jti": str(payload["jti"]) if payload.get("jti") else None,
                "exp": payload.get("exp"),
            }
        except JWTError as e:
            raise InvalidJWTToken() from e

    def decode_access_token(self, token: str) -> int:
        """
        :return: user_id
        :raises InvalidJWTToken: невалидный токен
        """
        return int(self.decode_access_token_claims(token)["user_id"])

    async def is_jti_revoked(self, jti: str | None) -> bool:
        if not jti or self.redis is None:
            return False
        return bool(await self.redis.get(f"{_JWT_DENY_PREFIX}{jti}"))

    async def revoke_access_token_jti(self, access_token: str | None) -> None:
        if not access_token or self.redis is None:
            return
        try:
            claims = self.decode_access_token_claims(access_token)
        except InvalidJWTToken:
            return
        jti = claims.get("jti")
        exp = claims.get("exp")
        if not jti or exp is None:
            return
        ttl = int(exp - datetime.now(UTC).timestamp())
        if ttl > 0:
            await self.redis.set(f"{_JWT_DENY_PREFIX}{jti}", "1", ex=ttl)

    def generate_data_for_access_token(
        self,
        user_id: int,
        *,
        token_version: int = 1,
    ) -> Dict[str, Any]:
        now = datetime.now(UTC)
        return {
            "sub": str(user_id),
            "typ": JWT_TYPE_ACCESS,
            "iss": JWT_ISSUER,
            "aud": JWT_AUDIENCE,
            "iat": now,
            "jti": uuid.uuid4().hex,
            "tv": int(token_version),
        }

    def create_access_token(
        self,
        user_id: int,
        expires_delta: timedelta = None,
        *,
        token_version: int = 1,
    ) -> str:
        to_encode = self.generate_data_for_access_token(user_id, token_version=token_version)

        # Установка времени истечения токена
        if expires_delta:
            expire = datetime.now(UTC) + expires_delta
        else:
            expire = datetime.now(UTC) + timedelta(minutes=self.config.tokens.access_token_expire_minutes)

        # Добавляем поле с временем истечения
        to_encode.update({"exp": expire})

        return self._encode_access_token(to_encode)

    async def create_token_response(
        self,
        user_id: int,
        *,
        token_version: int = 1,
        family_id: Optional[str] = None,
    ) -> TokenResponse:
        new_access_token = self.create_access_token(user_id=user_id, token_version=token_version)
        new_refresh_token = await self.refresh_token_service.create_token(
            user_id,
            family_id=family_id,
        )

        return TokenResponse(
            access_token=new_access_token,
            refresh_token=new_refresh_token.token,
            token_type="bearer",
        )

    async def refresh_tokens(self, old_refresh_token: str) -> TokenResponse:
        """
        Atomically rotates a refresh token and detects token reuse (revoking the whole family).
        :raise RefreshTokenNotFound: 401 on invalid/expired/reused/missing-user refresh token
        """
        revoked_token = await self.refresh_token_service.revoke_if_active(old_refresh_token)

        if not revoked_token:
            # Reuse detection: if token exists and was already revoked, revoke entire family
            existing = await self.refresh_token_service.get_token(old_refresh_token)
            if existing is not None and existing.is_revoked:
                await self.refresh_token_service.revoke_family(existing.family_id)
                logger.warning(
                    "Refresh token reuse detected for user_id=%s family_id=%s; family revoked.",
                    existing.user_id,
                    existing.family_id,
                )
            raise RefreshTokenNotFound("Invalid or expired refresh token")

        user = await self.users_service.get_user_by_id(revoked_token.user_id)
        if not user:
            await self.refresh_token_service.revoke_family(revoked_token.family_id)
            raise RefreshTokenNotFound("Invalid or expired refresh token")

        if not user.is_active:
            await self.refresh_token_service.revoke_family(revoked_token.family_id)
            raise UserInactive("User account is inactive.")

        return await self.create_token_response(
            user_id=user.id,
            token_version=user.token_version,
            family_id=revoked_token.family_id,
        )

    async def logout(
        self,
        refresh_token: str,
        *,
        user_id: Optional[int] = None,
        access_token: Optional[str] = None,
    ) -> LogoutResponse:
        await self.refresh_token_service.delete_token(refresh_token, user_id=user_id)
        await self.revoke_access_token_jti(access_token)
        return LogoutResponse(success=True)