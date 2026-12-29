from urllib.parse import parse_qs, urlparse

import pytest

from src.core.config import create_config
from src.core.redis import InMemoryAsyncRedis
from src.modules.auth.exception import GoogleOAuthStateInvalid, InvalidGoogleToken
from src.modules.auth.google_oauth_service import (
    OAUTH_BINDING_COOKIE_NAME,
    GoogleOAuthService,
)


class TestSafeNextPath:
    @pytest.mark.parametrize(
        "raw",
        [
            None,
            "",
            "   ",
            "https://evil.com",
            "http://evil.com/account/",
            "//evil.com",
            "///evil.com",
            "/\\evil.com",
            "\\/evil.com",
            "/\t/evil.com",
            "/\r/evil.com",
            "/\n/evil.com",
            "/\x00/evil.com",
            "/\x0b/evil.com",
            "/\x7f/evil.com",
            "\t/account/",
            "/account/\r\nSet-Cookie: a=b",
            "javascript:alert(1)",
            "account/",
        ],
    )
    def test_rejects_unsafe_next_paths(self, raw):
        assert GoogleOAuthService.build_safe_next_path(raw) == "/account/"

    @pytest.mark.parametrize(
        "raw,expected",
        [
            ("/account/", "/account/"),
            ("/catalog/?category=ropes&lang=de#top", "/catalog/?category=ropes&lang=de#top"),
            (" /configurator/ ", "/configurator/"),
            ("/account/?tab=security", "/account/?tab=security"),
        ],
    )
    def test_allows_safe_relative_paths(self, raw, expected):
        assert GoogleOAuthService.build_safe_next_path(raw) == expected


class TestGoogleOAuthBinding:
    @pytest.mark.asyncio
    async def test_state_requires_matching_binding_token_and_is_single_use(self):
        config = create_config()
        redis = InMemoryAsyncRedis()
        service = GoogleOAuthService(config=config, redis=redis)
        binding = service.generate_binding_token()

        auth_url = await service.create_authorization_url(
            redirect_uri="https://rope-pro-line.com/api/auth/google/callback",
            binding_token_hash=service.hash_binding_token(binding),
            next_path="/account/",
        )
        state = parse_qs(urlparse(auth_url).query)["state"][0]

        with pytest.raises(GoogleOAuthStateInvalid):
            await service.consume_state(state, binding_token=None)

        # State was consumed on the failed attempt and cannot be replayed
        with pytest.raises(GoogleOAuthStateInvalid):
            await service.consume_state(state, binding_token=binding)

        auth_url2 = await service.create_authorization_url(
            redirect_uri="https://rope-pro-line.com/api/auth/google/callback",
            binding_token_hash=service.hash_binding_token(binding),
            next_path="/account/",
        )
        state2 = parse_qs(urlparse(auth_url2).query)["state"][0]
        with pytest.raises(GoogleOAuthStateInvalid):
            await service.consume_state(state2, binding_token="wrong-cookie")

        auth_url3 = await service.create_authorization_url(
            redirect_uri="https://rope-pro-line.com/api/auth/google/callback",
            binding_token_hash=service.hash_binding_token(binding),
            next_path="/account/",
        )
        state3 = parse_qs(urlparse(auth_url3).query)["state"][0]
        payload = await service.consume_state(state3, binding_token=binding)
        assert payload["redirect_uri"] == "https://rope-pro-line.com/api/auth/google/callback"
        assert OAUTH_BINDING_COOKIE_NAME == "rpl_google_oauth_binding"

    @pytest.mark.asyncio
    async def test_exchange_code_requires_matching_binding_and_hides_hash(self):
        config = create_config()
        redis = InMemoryAsyncRedis()
        service = GoogleOAuthService(config=config, redis=redis)
        binding = service.generate_binding_token()

        code = await service.store_exchange_payload(
            {"access_token": "a", "refresh_token": "r", "next_url": "/account/"},
            binding_token_hash=service.hash_binding_token(binding),
        )
        with pytest.raises(InvalidGoogleToken):
            await service.consume_exchange_payload(code, binding_token="attacker-cookie")

        with pytest.raises(InvalidGoogleToken):
            await service.consume_exchange_payload(code, binding_token=binding)

        code2 = await service.store_exchange_payload(
            {"access_token": "a2", "refresh_token": "r2", "next_url": "/account/"},
            binding_token_hash=service.hash_binding_token(binding),
        )
        result = await service.consume_exchange_payload(code2, binding_token=binding)
        assert result == {"access_token": "a2", "refresh_token": "r2", "next_url": "/account/"}
        assert "binding_hash" not in result
