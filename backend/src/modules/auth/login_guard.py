import hashlib

from src.core.config import Config
from src.core.redis import AsyncRedisProtocol
from src.modules.auth.exception import TooManyLoginAttempts


def _hash_key_part(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()[:32]


class LoginGuard:
    """
    Защита от брутфорса и спама запросами сброса пароля через Redis:
    - мягкая блокировка по паре (IP + идентификатор);
    - высокий порог по самому идентификатору (снижает риск DoS чужого аккаунта);
    - cooldown на повторную отправку писем восстановления пароля.
    """

    def __init__(self, redis: AsyncRedisProtocol, config: Config):
        self.redis = redis
        self.config = config

    def _ip_id_key(self, ip: str, identifier: str) -> str:
        norm_ip = (ip or "unknown").strip()
        norm_id = identifier.strip().lower()
        return f"auth:fail:ip_id:{_hash_key_part(norm_ip)}:{_hash_key_part(norm_id)}"

    def _id_key(self, identifier: str) -> str:
        norm_id = identifier.strip().lower()
        return f"auth:fail:id:{_hash_key_part(norm_id)}"

    def _forgot_cooldown_key(self, email: str) -> str:
        return f"auth:forgot_cd:{_hash_key_part(email.strip().lower())}"

    async def ensure_not_locked(self, ip: str, identifier: str) -> None:
        sec = self.config.auth_security

        pair_key = self._ip_id_key(ip, identifier)
        pair_count_raw = await self.redis.get(pair_key)
        if pair_count_raw and int(pair_count_raw) >= sec.login_max_attempts_per_ip_id:
            ttl = await self.redis.ttl(pair_key)
            raise TooManyLoginAttempts(
                retry_after=ttl if ttl > 0 else sec.login_lockout_seconds_ip_id
            )

        id_key = self._id_key(identifier)
        id_count_raw = await self.redis.get(id_key)
        if id_count_raw and int(id_count_raw) >= sec.login_max_attempts_per_id:
            ttl = await self.redis.ttl(id_key)
            raise TooManyLoginAttempts(
                retry_after=ttl if ttl > 0 else sec.login_lockout_seconds_id
            )

    async def record_failure(self, ip: str, identifier: str) -> None:
        sec = self.config.auth_security

        pair_key = self._ip_id_key(ip, identifier)
        pair_count = await self.redis.incr(pair_key)
        if pair_count == 1 or pair_count == sec.login_max_attempts_per_ip_id or (await self.redis.ttl(pair_key)) == -1:
            await self.redis.expire(pair_key, sec.login_lockout_seconds_ip_id)

        id_key = self._id_key(identifier)
        id_count = await self.redis.incr(id_key)
        if id_count == 1 or id_count == sec.login_max_attempts_per_id or (await self.redis.ttl(id_key)) == -1:
            await self.redis.expire(id_key, sec.login_lockout_seconds_id)

    async def reset(self, ip: str, identifier: str) -> None:
        await self.redis.delete(
            self._ip_id_key(ip, identifier),
            self._id_key(identifier),
        )

    async def reset_identifier(self, identifier: str) -> None:
        await self.redis.delete(self._id_key(identifier))

    async def acquire_forgot_password_cooldown(self, email: str) -> bool:
        """Возвращает True, если можно отправить письмо (cooldown не активен)."""
        key = self._forgot_cooldown_key(email)
        acquired = await self.redis.set(
            key,
            "1",
            ex=self.config.auth_security.forgot_password_cooldown_seconds,
            nx=True,
        )
        return bool(acquired)
