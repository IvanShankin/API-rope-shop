from urllib.parse import parse_qs, urlparse

import pytest
from pydantic import ValidationError

from src.core.config import create_config
from src.core.redis import InMemoryAsyncRedis
from src.modules.auth.exception import GoogleOAuthStateInvalid, InvalidGoogleToken
from src.modules.auth.google_oauth_service import (
    OAUTH_BINDING_COOKIE_NAME,
    GoogleOAuthService,
)
from src.modules.users.models_dto import RegisterUserRequestDTO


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


class TestUsernameValidation:
    @pytest.mark.parametrize(
        "bad_username",
        [
            "victim@rope-pro-line.com",
            "user@name",
            "has space",
            "has\ttab",
            "has\nnewline",
            "x" * 65,
        ],
    )
    def test_rejects_invalid_or_email_like_username(self, bad_username):
        with pytest.raises(ValidationError):
            RegisterUserRequestDTO(
                email="attacker@example.com",
                username=bad_username,
                password="StrongPassword123",
            )

    def test_normalizes_whitespace_username_to_none(self):
        dto = RegisterUserRequestDTO(
            email="user@example.com",
            username="   ",
            password="StrongPassword123",
        )
        assert dto.username is None

    def test_allows_regular_username(self):
        dto = RegisterUserRequestDTO(
            email="user@example.com",
            username="  sailor_01  ",
            password="StrongPassword123",
        )
        assert dto.username == "sailor_01"

    @pytest.mark.asyncio
    async def test_login_lookup_handles_legacy_collision_without_500(self):
        from types import SimpleNamespace
        from unittest.mock import AsyncMock, MagicMock

        from src.modules.users.repository import UsersRepository

        user_email = SimpleNamespace(id=1, email="victim@example.com", username=None)
        user_spoof = SimpleNamespace(id=2, email="attacker@example.com", username="victim@example.com")

        mock_scalars = MagicMock()
        mock_scalars.all.return_value = [user_spoof, user_email]
        mock_result = MagicMock()
        mock_result.scalars.return_value = mock_scalars
        mock_session = AsyncMock()
        mock_session.execute.return_value = mock_result

        repo = UsersRepository(session=mock_session)
        found = await repo.get_user_by_username_or_email("victim@example.com")
        assert found is user_email


class TestSecretKeyValidation:
    def test_rejects_empty_secret_key_in_any_mode(self, monkeypatch):
        from src.core.config.config import EnvConfig

        monkeypatch.setenv("MODE", "TEST")
        monkeypatch.setenv("SECRET_KEY", "   ")
        with pytest.raises(ValueError, match="cannot be empty"):
            EnvConfig.build()

    @pytest.mark.parametrize(
        "weak_secret",
        [
            "short-secret",
            "your_secret_key_here",
            "test-secret-key-not-for-prod",
            "a" * 31,
        ],
    )
    def test_rejects_weak_or_placeholder_secret_in_prod(self, monkeypatch, weak_secret):
        from src.core.config.config import EnvConfig

        monkeypatch.setenv("MODE", "PROD")
        monkeypatch.setenv("SECRET_KEY", weak_secret)
        with pytest.raises(ValueError, match="strong secret"):
            EnvConfig.build()

    def test_accepts_strong_secret_in_prod(self, monkeypatch):
        from src.core.config.config import EnvConfig

        strong = "K" * 48
        monkeypatch.setenv("MODE", "PROD")
        monkeypatch.setenv("SECRET_KEY", strong)
        env = EnvConfig.build()
        assert env.secret_key == strong

    def test_token_service_refuses_empty_secret(self):
        from types import SimpleNamespace

        from src.modules.auth.token_service import TokenService

        fake_cfg = SimpleNamespace(
            env=SimpleNamespace(secret_key=""),
            tokens=SimpleNamespace(algorithm="HS256", access_token_expire_minutes=30),
        )
        service = TokenService(config=fake_cfg, users_service=None, refresh_token_service=None)
        with pytest.raises(ValueError, match="must not be empty"):
            service.create_access_token(user_id=1)
        with pytest.raises(ValueError, match="must not be empty"):
            service.decode_access_token("fake.jwt.token")


class TestTurnstileSecurity:
    def test_prod_requires_turnstile_secret_key(self, monkeypatch):
        from src.core.config.config import AuthSecurityConfig, EnvConfig

        monkeypatch.setenv("MODE", "PROD")
        monkeypatch.setenv("SECRET_KEY", "S" * 48)
        monkeypatch.delenv("TURNSTILE_SECRET_KEY", raising=False)
        env = EnvConfig.build()
        with pytest.raises(ValueError, match="TURNSTILE_SECRET_KEY"):
            AuthSecurityConfig.build(conf_env=env)

    def test_prod_derives_hostnames_excluding_localhost(self, monkeypatch):
        from src.core.config.config import (
            AuthSecurityConfig,
            CorsConfig,
            EnvConfig,
            GoogleOAuthConfig,
        )

        monkeypatch.setenv("MODE", "PROD")
        monkeypatch.setenv("SECRET_KEY", "S" * 48)
        monkeypatch.setenv("TURNSTILE_SECRET_KEY", "ts-secret")
        monkeypatch.setenv("FRONTEND_URL", "https://rope-pro-line.com")
        monkeypatch.delenv("TURNSTILE_ALLOWED_HOSTNAMES", raising=False)
        env = EnvConfig.build()
        cors = CorsConfig.build()
        google = GoogleOAuthConfig.build(env)
        sec = AuthSecurityConfig.build(conf_env=env, cors_config=cors, google_oauth=google)
        assert "rope-pro-line.com" in sec.turnstile_allowed_hostnames
        assert "www.rope-pro-line.com" in sec.turnstile_allowed_hostnames
        assert "localhost" not in sec.turnstile_allowed_hostnames
        assert "127.0.0.1" not in sec.turnstile_allowed_hostnames

    @pytest.mark.asyncio
    async def test_verify_turnstile_fails_closed_in_prod_without_secret(self):
        from types import SimpleNamespace

        from src.modules.auth.captcha_service import CaptchaService
        from src.modules.auth.exception import CaptchaVerificationError

        cfg = SimpleNamespace(
            env=SimpleNamespace(mode="PROD"),
            auth_security=SimpleNamespace(turnstile_secret_key="", turnstile_allowed_hostnames=[]),
        )
        service = CaptchaService(config=cfg)
        with pytest.raises(CaptchaVerificationError):
            await service.verify_turnstile("some-token")

    @pytest.mark.asyncio
    async def test_verify_turnstile_skips_in_test_without_secret(self):
        from types import SimpleNamespace

        from src.modules.auth.captcha_service import CaptchaService

        cfg = SimpleNamespace(
            env=SimpleNamespace(mode="TEST"),
            auth_security=SimpleNamespace(turnstile_secret_key="", turnstile_allowed_hostnames=[]),
        )
        service = CaptchaService(config=cfg)
        await service.verify_turnstile(None)

    @pytest.mark.asyncio
    @pytest.mark.parametrize(
        "response_json,should_pass",
        [
            ({"success": True, "hostname": "rope-pro-line.com"}, True),
            ({"success": True, "hostname": "WWW.ROPE-PRO-LINE.COM"}, True),
            ({"success": True, "hostname": "staging.example.com"}, False),
            ({"success": True}, False),
            ({"success": False, "hostname": "rope-pro-line.com"}, False),
        ],
    )
    async def test_verify_turnstile_checks_hostname(self, monkeypatch, response_json, should_pass):
        from types import SimpleNamespace
        from unittest.mock import MagicMock

        from src.modules.auth import captcha_service as mod
        from src.modules.auth.exception import CaptchaVerificationError

        fake_response = MagicMock()
        fake_response.raise_for_status = MagicMock()
        fake_response.json.return_value = response_json

        class FakeAsyncClient:
            def __init__(self, *args, **kwargs):
                pass

            async def __aenter__(self):
                return self

            async def __aexit__(self, *args):
                return False

            async def post(self, *args, **kwargs):
                return fake_response

        monkeypatch.setattr(mod.httpx, "AsyncClient", FakeAsyncClient)

        cfg = SimpleNamespace(
            env=SimpleNamespace(mode="PROD"),
            auth_security=SimpleNamespace(
                turnstile_secret_key="ts-secret",
                turnstile_allowed_hostnames=["rope-pro-line.com", "www.rope-pro-line.com"],
            ),
        )
        service = mod.CaptchaService(config=cfg)
        if should_pass:
            await service.verify_turnstile("valid-token", remote_ip="1.2.3.4")
        else:
            with pytest.raises(CaptchaVerificationError):
                await service.verify_turnstile("valid-token", remote_ip="1.2.3.4")
