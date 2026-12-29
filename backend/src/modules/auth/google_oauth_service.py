import asyncio
import base64
import hashlib
import hmac
import json
import logging
import re
import secrets
import time
from typing import Any
from urllib.parse import urlencode, urlparse, urlsplit

import httpx
from fastapi import Request
from jose import JWTError, jwt
from slowapi.util import get_remote_address

from src.core.config import Config
from src.core.rate_limit import is_trusted_proxy
from src.core.redis import AsyncRedisProtocol
from src.modules.auth.exception import (
    GoogleEmailNotVerified,
    GoogleOAuthNotConfigured,
    GoogleOAuthStateInvalid,
    InvalidGoogleToken,
)
from src.modules.auth.models_dto import GoogleUserInfo
from src.modules.users.models import AccountType

logger = logging.getLogger(__name__)

GOOGLE_AUTH_URL = "https://accounts.google.com/o/oauth2/v2/auth"
GOOGLE_TOKEN_URL = "https://oauth2.googleapis.com/token"
GOOGLE_JWKS_URL = "https://www.googleapis.com/oauth2/v3/certs"
GOOGLE_VALID_ISSUERS = ("https://accounts.google.com", "accounts.google.com")
OAUTH_BINDING_COOKIE_NAME = "rpl_google_oauth_binding"

_MAX_AGE_RE = re.compile(r"max-age=(\d+)")

# Кэш публичных ключей Google JWKS в памяти процесса
_jwks_cache: dict[str, Any] = {"keys": [], "expires_at": 0.0}
_jwks_lock = asyncio.Lock()


def _generate_code_verifier() -> str:
    return secrets.token_urlsafe(64)


def _build_code_challenge(code_verifier: str) -> str:
    digest = hashlib.sha256(code_verifier.encode("ascii")).digest()
    return base64.urlsafe_b64encode(digest).rstrip(b"=").decode("ascii")


def _extract_cache_ttl(cache_control: str | None, default_ttl: int = 3600) -> int:
    if not cache_control:
        return default_ttl
    match = _MAX_AGE_RE.search(cache_control)
    if not match:
        return default_ttl
    return max(60, int(match.group(1)))


class GoogleOAuthService:
    """
    OAuth 2.0 Authorization Code + PKCE поток для входа/регистрации через Google:
    - state, nonce и code_verifier хранятся в Redis с коротким TTL (одноразовый GETDEL);
    - id_token проверяется по Google JWKS (подпись RS256, iss, aud, exp, nonce, email_verified);
    - вместо передачи JWT в URL используется одноразовый exchange code (TTL 60 сек).
    """

    def __init__(self, config: Config, redis: AsyncRedisProtocol):
        self.config = config
        self.redis = redis

    def _state_key(self, state: str) -> str:
        return f"auth:google_state:{state}"

    def _exchange_key(self, code: str) -> str:
        return f"auth:google_exchange:{code}"

    def _ensure_configured(self) -> None:
        if not self.config.google_oauth.is_configured:
            raise GoogleOAuthNotConfigured("Google OAuth client credentials are not configured")

    def resolve_redirect_uri(self, request: Request) -> str:
        """
        Подбирает redirect_uri строго из allowlist (защита от Host Header Poisoning).
        """
        cfg = self.config.google_oauth
        if cfg.redirect_uri:
            return cfg.redirect_uri

        allowed = set(cfg.allowed_redirect_uris)
        direct_ip = get_remote_address(request)
        trusted = is_trusted_proxy(direct_ip)

        schemes: list[str] = []
        if trusted:
            fwd_proto = (request.headers.get("X-Forwarded-Proto") or "").split(",")[0].strip().lower()
            if fwd_proto in ("http", "https"):
                schemes.append(fwd_proto)
        if request.url.scheme in ("http", "https") and request.url.scheme not in schemes:
            schemes.append(request.url.scheme)

        hosts: list[str] = []
        host_header = (request.headers.get("Host") or "").strip()
        if host_header:
            hosts.append(host_header)
        if trusted:
            fwd_host = (request.headers.get("X-Forwarded-Host") or "").split(",")[0].strip()
            if fwd_host and fwd_host not in hosts:
                hosts.append(fwd_host)
        if request.url.netloc and request.url.netloc not in hosts:
            hosts.append(request.url.netloc)

        for scheme in schemes:
            for host in hosts:
                for path in ("/api/auth/google/callback", "/auth/google/callback"):
                    candidate = f"{scheme}://{host}{path}"
                    if candidate in allowed:
                        return candidate

        raise GoogleOAuthNotConfigured(
            "Request origin does not match any allowed Google OAuth redirect URI"
        )

    def extract_frontend_origin(self, redirect_uri: str | None) -> str:
        """Определяет origin фронтенда для финального редиректа."""
        cfg = self.config.google_oauth
        if redirect_uri:
            parsed = urlparse(redirect_uri)
            if parsed.scheme in ("http", "https") and parsed.netloc:
                # При прямом локальном запуске API на 8018 фронт обычно крутится на default_frontend_url
                if parsed.netloc == "localhost:8018":
                    return cfg.default_frontend_url
                return f"{parsed.scheme}://{parsed.netloc}"
        return cfg.default_frontend_url

    @staticmethod
    def build_safe_next_path(next_path: str | None) -> str:
        """Пропускает только безопасные относительные пути (защита от Open Redirect)."""
        if not next_path:
            return "/account/"
        if any(ord(ch) < 0x20 or ord(ch) == 0x7F for ch in next_path):
            return "/account/"
        cleaned = next_path.strip()
        if (
            not cleaned.startswith("/")
            or cleaned.startswith("//")
            or "\\" in cleaned
        ):
            return "/account/"
        parsed = urlsplit(cleaned)
        if (
            parsed.scheme
            or parsed.netloc
            or not parsed.path.startswith("/")
            or parsed.path.startswith("//")
        ):
            return "/account/"
        return cleaned

    def build_frontend_redirect_url(
        self,
        frontend_origin: str,
        params: dict[str, str],
    ) -> str:
        callback_path = self.config.google_oauth.frontend_callback_path
        query = urlencode(params)
        return f"{frontend_origin.rstrip('/')}{callback_path}?{query}"

    @staticmethod
    def generate_binding_token() -> str:
        return secrets.token_urlsafe(32)

    @staticmethod
    def hash_binding_token(raw_token: str) -> str:
        return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()

    async def create_authorization_url(
        self,
        redirect_uri: str,
        binding_token_hash: str,
        account_type: AccountType = AccountType.B2C,
        next_path: str | None = None,
        lang: str | None = None,
    ) -> str:
        self._ensure_configured()
        if not binding_token_hash:
            raise ValueError("binding_token_hash is required")

        safe_account_type = account_type if account_type in (AccountType.B2C, AccountType.B2B) else AccountType.B2C
        safe_next = self.build_safe_next_path(next_path)
        state = secrets.token_urlsafe(32)
        nonce = secrets.token_urlsafe(32)
        code_verifier = _generate_code_verifier()
        code_challenge = _build_code_challenge(code_verifier)

        state_payload = {
            "nonce": nonce,
            "code_verifier": code_verifier,
            "redirect_uri": redirect_uri,
            "account_type": safe_account_type.value,
            "next_url": safe_next,
            "lang": lang.strip().lower()[:10] if lang else None,
            "binding_hash": binding_token_hash,
        }
        await self.redis.set(
            self._state_key(state),
            json.dumps(state_payload),
            ex=self.config.google_oauth.state_ttl_seconds,
        )

        params = {
            "client_id": self.config.google_oauth.client_id,
            "redirect_uri": redirect_uri,
            "response_type": "code",
            "scope": "openid email profile",
            "state": state,
            "nonce": nonce,
            "code_challenge": code_challenge,
            "code_challenge_method": "S256",
            "prompt": "select_account",
        }
        return f"{GOOGLE_AUTH_URL}?{urlencode(params)}"

    async def consume_state(
        self,
        state: str | None,
        binding_token: str | None = None,
    ) -> dict[str, Any]:
        if not state or len(state) > 256:
            raise GoogleOAuthStateInvalid("Missing or invalid OAuth state")
        raw = await self.redis.getdel(self._state_key(state))
        if not raw:
            raise GoogleOAuthStateInvalid("OAuth state expired or already used")
        try:
            payload = json.loads(raw)
        except json.JSONDecodeError as e:
            raise GoogleOAuthStateInvalid("Corrupted OAuth state") from e
        if not isinstance(payload, dict) or not payload.get("code_verifier") or not payload.get("redirect_uri"):
            raise GoogleOAuthStateInvalid("Incomplete OAuth state")
        expected_binding_hash = payload.get("binding_hash")
        if (
            not isinstance(expected_binding_hash, str)
            or not expected_binding_hash
            or not binding_token
            or not hmac.compare_digest(self.hash_binding_token(binding_token), expected_binding_hash)
        ):
            raise GoogleOAuthStateInvalid("OAuth state browser binding mismatch")
        return payload

    async def _fetch_jwks(self, force_refresh: bool = False) -> list[dict[str, Any]]:
        now = time.monotonic()
        if not force_refresh and _jwks_cache["keys"] and _jwks_cache["expires_at"] > now:
            return _jwks_cache["keys"]

        async with _jwks_lock:
            now = time.monotonic()
            if not force_refresh and _jwks_cache["keys"] and _jwks_cache["expires_at"] > now:
                return _jwks_cache["keys"]

            try:
                async with httpx.AsyncClient(timeout=10.0) as client:
                    response = await client.get(GOOGLE_JWKS_URL)
                    response.raise_for_status()
                    data = response.json()
            except httpx.HTTPError as e:
                logger.error("Failed to fetch Google JWKS: %s", e)
                raise InvalidGoogleToken("Could not verify Google token signature") from e

            keys = data.get("keys")
            if not isinstance(keys, list) or not keys:
                raise InvalidGoogleToken("Google JWKS response is empty")

            ttl = _extract_cache_ttl(response.headers.get("Cache-Control"))
            _jwks_cache["keys"] = keys
            _jwks_cache["expires_at"] = time.monotonic() + ttl
            return keys

    async def _verify_id_token(self, id_token: str, expected_nonce: str) -> GoogleUserInfo:
        try:
            header = jwt.get_unverified_header(id_token)
        except JWTError as e:
            raise InvalidGoogleToken("Malformed Google ID token header") from e

        alg = header.get("alg")
        kid = header.get("kid")
        if alg != "RS256" or not kid:
            raise InvalidGoogleToken("Unsupported Google ID token algorithm or missing key id")

        keys = await self._fetch_jwks(force_refresh=False)
        jwk = next((k for k in keys if k.get("kid") == kid), None)
        if jwk is None:
            keys = await self._fetch_jwks(force_refresh=True)
            jwk = next((k for k in keys if k.get("kid") == kid), None)
        if jwk is None:
            raise InvalidGoogleToken("Google signing key not found")

        try:
            claims = jwt.decode(
                id_token,
                jwk,
                algorithms=["RS256"],
                audience=self.config.google_oauth.client_id,
                options={
                    "verify_exp": True,
                    "verify_iss": False,
                    "verify_at_hash": False,
                },
            )
        except JWTError as e:
            raise InvalidGoogleToken("Google ID token validation failed") from e

        if claims.get("iss") not in GOOGLE_VALID_ISSUERS:
            raise InvalidGoogleToken("Invalid Google token issuer")

        token_nonce = str(claims.get("nonce") or "")
        if not expected_nonce or not hmac.compare_digest(token_nonce, expected_nonce):
            raise InvalidGoogleToken("Google token nonce mismatch")

        if claims.get("email_verified") is not True:
            raise GoogleEmailNotVerified("Google email is not verified")

        sub = claims.get("sub")
        email = claims.get("email")
        if not isinstance(sub, str) or not sub.strip() or not isinstance(email, str) or not email.strip():
            raise InvalidGoogleToken("Google token missing required claims")

        name = claims.get("name")
        return GoogleUserInfo(
            sub=sub.strip(),
            email=email.strip().lower(),
            email_verified=True,
            full_name=name.strip()[:500] if isinstance(name, str) and name.strip() else None,
        )

    async def exchange_code_for_user_info(
        self,
        code: str,
        code_verifier: str,
        redirect_uri: str,
        expected_nonce: str,
    ) -> GoogleUserInfo:
        self._ensure_configured()

        data = {
            "code": code,
            "client_id": self.config.google_oauth.client_id,
            "client_secret": self.config.google_oauth.client_secret,
            "redirect_uri": redirect_uri,
            "grant_type": "authorization_code",
            "code_verifier": code_verifier,
        }
        try:
            async with httpx.AsyncClient(timeout=10.0) as client:
                response = await client.post(GOOGLE_TOKEN_URL, data=data)
                if response.status_code != 200:
                    logger.warning("Google token exchange failed with status %s", response.status_code)
                    raise InvalidGoogleToken("Google authorization code exchange failed")
                token_data = response.json()
        except httpx.HTTPError as e:
            logger.error("Google token exchange network error: %s", e)
            raise InvalidGoogleToken("Google token exchange unavailable") from e

        id_token = token_data.get("id_token")
        if not isinstance(id_token, str) or not id_token:
            raise InvalidGoogleToken("Google response does not include id_token")

        return await self._verify_id_token(id_token=id_token, expected_nonce=expected_nonce)

    async def store_exchange_payload(
        self,
        payload: dict[str, Any],
        binding_token_hash: str,
    ) -> str:
        if not binding_token_hash:
            raise ValueError("binding_token_hash is required")
        exchange_code = secrets.token_urlsafe(32)
        stored_payload = {
            **payload,
            "binding_hash": binding_token_hash,
        }
        await self.redis.set(
            self._exchange_key(exchange_code),
            json.dumps(stored_payload),
            ex=self.config.google_oauth.exchange_code_ttl_seconds,
        )
        return exchange_code

    async def consume_exchange_payload(
        self,
        exchange_code: str,
        binding_token: str | None = None,
    ) -> dict[str, Any]:
        if not exchange_code or len(exchange_code) > 256:
            raise InvalidGoogleToken("Invalid Google exchange code")
        raw = await self.redis.getdel(self._exchange_key(exchange_code))
        if not raw:
            raise InvalidGoogleToken("Google exchange code expired or already used")
        try:
            payload = json.loads(raw)
        except json.JSONDecodeError as e:
            raise InvalidGoogleToken("Corrupted Google exchange payload") from e
        if not isinstance(payload, dict):
            raise InvalidGoogleToken("Corrupted Google exchange payload")
        expected_binding_hash = payload.pop("binding_hash", None)
        if (
            not isinstance(expected_binding_hash, str)
            or not expected_binding_hash
            or not binding_token
            or not hmac.compare_digest(self.hash_binding_token(binding_token), expected_binding_hash)
        ):
            raise InvalidGoogleToken("Google exchange code browser binding mismatch")
        return payload
