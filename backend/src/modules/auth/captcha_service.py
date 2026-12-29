import logging

import httpx

from src.core.config import Config
from src.modules.auth.exception import CaptchaVerificationError

logger = logging.getLogger(__name__)

TURNSTILE_VERIFY_URL = "https://challenges.cloudflare.com/turnstile/v0/siteverify"


class CaptchaService:
    """Серверная проверка Cloudflare Turnstile. В PROD fail-closed и проверяется hostname."""

    def __init__(self, config: Config):
        self.config = config

    async def verify_turnstile(self, token: str | None, remote_ip: str | None = None) -> None:
        secret = self.config.auth_security.turnstile_secret_key
        if not secret:
            if self.config.env.mode.upper() in ("PROD", "PRODUCTION"):
                raise CaptchaVerificationError("Captcha verification is not configured")
            return

        if not token or not token.strip():
            raise CaptchaVerificationError("Captcha token is required")

        payload = {
            "secret": secret,
            "response": token.strip(),
        }
        if remote_ip:
            payload["remoteip"] = remote_ip

        try:
            async with httpx.AsyncClient(timeout=10.0) as client:
                response = await client.post(TURNSTILE_VERIFY_URL, data=payload)
                response.raise_for_status()
                result = response.json()
        except httpx.HTTPError as e:
            logger.warning("Turnstile verification request failed: %s", e)
            raise CaptchaVerificationError("Captcha verification unavailable") from e

        if not result.get("success"):
            logger.info("Turnstile rejected token: %s", result.get("error-codes"))
            raise CaptchaVerificationError("Captcha verification failed")

        allowed_hostnames = {
            h.strip().lower()
            for h in (self.config.auth_security.turnstile_allowed_hostnames or [])
            if h.strip()
        }
        if allowed_hostnames:
            hostname = result.get("hostname")
            if not isinstance(hostname, str) or hostname.strip().lower() not in allowed_hostnames:
                logger.warning(
                    "Turnstile rejected hostname: %r (allowed=%s)",
                    hostname,
                    sorted(allowed_hostnames),
                )
                raise CaptchaVerificationError("Captcha verification failed")
