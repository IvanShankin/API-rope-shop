import hashlib
import re
from datetime import datetime, timedelta, UTC
from urllib.parse import parse_qs, urlparse

import pytest
from sqlalchemy import select
from starlette.requests import Request

from src.modules.auth.depends import get_captcha_service, get_google_oauth_service
from src.modules.auth.exception import (
    CaptchaVerificationError,
    GoogleEmailNotVerified,
    GoogleOAuthNotConfigured,
)
from src.modules.auth.google_oauth_service import GoogleOAuthService
from src.modules.auth.models import PasswordResetToken
from src.modules.auth.models_dto import (
    AuthResponse,
    ForgotPasswordResponse,
    GoogleExchangeResponse,
    GoogleUserInfo,
    LogoutRequest,
    RefreshTokenRequest,
    ResetPasswordResponse,
    TokenResponse,
)
from src.modules.refresh_tokens.models import RefreshToken
from src.modules.refresh_tokens.repository import hash_refresh_token
from src.modules.senders.depends import get_email_sender_service
from src.modules.users.models import AccountType, User, UserRole
from src.modules.users.models_dto import UserResponse
from tests.helpers.functions import comparison_models
from tests.modules.auth.fixtures.models_dto import CreatePasswordResetTokenFixtureDTO
from tests.modules.refresh_tokens.fixtures.models_dto import CreateRefreshTokenFixtureDTO
from tests.modules.users.fixtures.models_dto import CreateUserFixtureDTO


class CapturingEmailSender:
    def __init__(self) -> None:
        self.sent: list[dict] = []

    async def send_email(self, to_email: str, subject: str, body: str, from_email=None, html_body=None) -> bool:
        self.sent.append(
            {
                "to_email": to_email,
                "subject": subject,
                "body": body,
                "html_body": html_body,
            }
        )
        return True


class FakeGoogleOAuthService(GoogleOAuthService):
    def __init__(self, config, redis, user_info: GoogleUserInfo | None = None, error: Exception | None = None):
        super().__init__(config=config, redis=redis)
        self.fake_user_info = user_info
        self.fake_error = error

    async def exchange_code_for_user_info(
        self,
        code: str,
        code_verifier: str,
        redirect_uri: str,
        expected_nonce: str,
    ) -> GoogleUserInfo:
        if self.fake_error is not None:
            raise self.fake_error
        assert code
        assert code_verifier
        assert redirect_uri
        assert expected_nonce
        return self.fake_user_info


class PassingCaptchaService:
    async def verify_turnstile(self, token: str | None, remote_ip: str | None = None) -> None:
        return None


class FailingCaptchaService:
    async def verify_turnstile(self, token: str | None, remote_ip: str | None = None) -> None:
        raise CaptchaVerificationError("Captcha verification failed")


@pytest.fixture(autouse=True)
def _mock_passing_captcha(app_fastapi):
    previous = app_fastapi.dependency_overrides.get(get_captcha_service)
    app_fastapi.dependency_overrides[get_captcha_service] = lambda: PassingCaptchaService()
    try:
        yield
    finally:
        if previous is None:
            app_fastapi.dependency_overrides.pop(get_captcha_service, None)
        else:
            app_fastapi.dependency_overrides[get_captcha_service] = previous


def _make_request(scheme: str, host: str, headers: dict[str, str] | None = None) -> Request:
    raw_headers = [(b"host", host.encode("latin-1"))]
    if headers:
        for k, v in headers.items():
            raw_headers.append((k.lower().encode("latin-1"), v.encode("latin-1")))
    scope = {
        "type": "http",
        "method": "GET",
        "scheme": scheme,
        "path": "/auth/google/login",
        "headers": raw_headers,
        "query_string": b"",
        "client": ("127.0.0.1", 12345),
    }
    return Request(scope)


class TestsForSuccess:

    @pytest.mark.asyncio
    async def test_register_b2c_autologin_without_username(
        self,
        session_db,
        client_for_tests,
    ):
        response = await client_for_tests.post(
            "/auth/register",
            json={
                "email": "  New.Client@Example.DE ",
                "password": "StrongPassword123",
                "account_type": "b2c",
                "company_name": "Should Be Ignored",
                "vat_id": "DE999999999",
            },
        )

        assert response.status_code == 201
        auth = AuthResponse.model_validate(response.json())
        assert auth.is_new_user is True
        assert auth.user.email == "new.client@example.de"
        assert auth.user.username is None
        assert auth.user.account_type == AccountType.B2C
        assert auth.user.role == UserRole.USER
        assert auth.user.email_verified is False
        assert auth.user.has_password is True
        assert auth.user.google_linked is False
        assert "hashed_password" not in response.json()["user"]
        assert "google_sub" not in response.json()["user"]
        assert auth.user.last_login_at is not None
        assert auth.user.company_name is None
        assert auth.user.vat_id is None

        me_res = await client_for_tests.get(
            "/users/me",
            headers={"Authorization": f"Bearer {auth.access_token}"},
        )
        assert me_res.status_code == 200
        assert "hashed_password" not in me_res.json()
        assert "google_sub" not in me_res.json()
        me = UserResponse.model_validate(me_res.json())
        assert comparison_models(auth.user, me)

    @pytest.mark.asyncio
    async def test_register_b2b_with_optional_company_fields(
        self,
        session_db,
        client_for_tests,
    ):
        response = await client_for_tests.post(
            "/auth/register",
            json={
                "email": "buyer@nordsee-yachting.de",
                "password": "StrongPassword123",
                "account_type": "b2b",
                "company_name": "Nordsee Yachting GmbH",
                "vat_id": " de318492051 ",
                "company_phone": "+49 40 5550100",
                "company_website": "https://nordsee-yachting.de",
                "company_info": "Yacht rigging services",
            },
        )

        assert response.status_code == 201
        auth = AuthResponse.model_validate(response.json())
        assert auth.user.account_type == AccountType.B2B
        assert auth.user.vat_id == "DE318492051"
        assert auth.user.company_name == "Nordsee Yachting GmbH"

        user_db = (await session_db.execute(select(User).where(User.id == auth.user.id))).scalar_one()
        assert user_db.company_info == "Yacht rigging services"

    @pytest.mark.asyncio
    async def test_login(
        self,
        session_db,
        client_for_tests,
        create_user_fixture,
    ):
        user, _ = await create_user_fixture(
            new_user=CreateUserFixtureDTO(
                password="test_password",
            )
        )
        response = await client_for_tests.post(
            "/auth/login",
            data={
                "username": user.email.upper(),
                "password": "test_password",
            },
        )

        assert response.status_code == 200
        token = TokenResponse.model_validate(response.json())

        token_db = (
            await session_db.execute(
                select(RefreshToken).where(RefreshToken.token == hash_refresh_token(token.refresh_token))
            )
        ).scalar_one_or_none()
        assert token_db

        user_db = (await session_db.execute(select(User).where(User.id == user.id))).scalar_one()
        assert user_db.last_login_at is not None

    @pytest.mark.asyncio
    async def test_refresh_tokens(
        self,
        session_db,
        client_for_tests,
        create_user_fixture,
        create_refresh_token_fixture,
    ):
        old_token = await create_refresh_token_fixture(new_refresh_token=CreateRefreshTokenFixtureDTO())

        response = await client_for_tests.post(
            "/auth/refresh_tokens",
            json=RefreshTokenRequest(
                refresh_token=old_token.token,
            ).model_dump(),
        )

        assert response.status_code == 200
        new_token = TokenResponse.model_validate(response.json())

        token_db = (
            await session_db.execute(
                select(RefreshToken).where(RefreshToken.token == hash_refresh_token(old_token.token))
            )
        ).scalar_one_or_none()
        assert token_db.is_revoked

        new_token_db = (
            await session_db.execute(
                select(RefreshToken).where(RefreshToken.token == hash_refresh_token(new_token.refresh_token))
            )
        ).scalar_one_or_none()
        assert new_token_db

    @pytest.mark.asyncio
    async def test_logout(
        self,
        session_db,
        client_for_tests,
        create_user_fixture,
        create_refresh_token_fixture,
    ):
        user, accesses_token = await create_user_fixture(new_user=CreateUserFixtureDTO())

        token = await create_refresh_token_fixture(
            new_refresh_token=CreateRefreshTokenFixtureDTO(
                user_id=user.id,
            )
        )

        response = await client_for_tests.post(
            "/auth/logout",
            headers={"Authorization": f"Bearer {accesses_token}"},
            json=LogoutRequest(
                refresh_token=token.token,
            ).model_dump(),
        )

        assert response.status_code == 200
        token_db = (
            await session_db.execute(
                select(RefreshToken).where(RefreshToken.token == hash_refresh_token(token.token))
            )
        ).scalar_one_or_none()
        assert not token_db


class TestsForFailure:

    @pytest.mark.asyncio
    async def test_register_duplicate_email_case_insensitive_returns_409(
        self,
        client_for_tests,
    ):
        first = await client_for_tests.post(
            "/auth/register",
            json={"email": "Duplicate@Example.DE", "password": "StrongPassword123"},
        )
        assert first.status_code == 201

        second = await client_for_tests.post(
            "/auth/register",
            json={"email": "duplicate@example.de", "password": "StrongPassword123"},
        )
        assert second.status_code == 409

    @pytest.mark.asyncio
    async def test_register_captcha_failure_returns_400(
        self,
        app_fastapi,
        client_for_tests,
    ):
        app_fastapi.dependency_overrides[get_captcha_service] = lambda: FailingCaptchaService()
        try:
            res = await client_for_tests.post(
                "/auth/register",
                json={"email": "bot@example.de", "password": "StrongPassword123"},
            )
            assert res.status_code == 400
        finally:
            app_fastapi.dependency_overrides.pop(get_captcha_service, None)

    @pytest.mark.asyncio
    async def test_login_bruteforce_lockout_returns_429(
        self,
        client_for_tests,
        create_user_fixture,
    ):
        user, _ = await create_user_fixture(
            new_user=CreateUserFixtureDTO(password="correct_password_123")
        )

        for _ in range(5):
            fail_res = await client_for_tests.post(
                "/auth/login",
                data={"username": user.email, "password": "wrong_password"},
            )
            assert fail_res.status_code == 401

        locked_res = await client_for_tests.post(
            "/auth/login",
            data={"username": user.email, "password": "correct_password_123"},
        )
        assert locked_res.status_code == 429
        assert "Retry-After" in locked_res.headers

    @pytest.mark.asyncio
    async def test_login_inactive_user_returns_403(
        self,
        client_for_tests,
        create_user_fixture,
    ):
        user, _ = await create_user_fixture(
            new_user=CreateUserFixtureDTO(
                password="test_password",
                is_active=False,
            )
        )
        response = await client_for_tests.post(
            "/auth/login",
            data={
                "username": user.username,
                "password": "test_password",
            },
        )

        assert response.status_code == 403
        assert response.json()["detail"] == "User account is inactive"

    @pytest.mark.asyncio
    async def test_inactive_user_token_access_returns_403(
        self,
        client_for_tests,
        create_user_fixture,
    ):
        user, access_token = await create_user_fixture(
            new_user=CreateUserFixtureDTO(
                is_active=False,
            )
        )
        response = await client_for_tests.get(
            "/users/me",
            headers={"Authorization": f"Bearer {access_token}"},
        )

        assert response.status_code == 403
        assert response.json()["detail"] == "User account is inactive"

    @pytest.mark.asyncio
    async def test_revoked_refresh_token_fails(
        self,
        client_for_tests,
        create_refresh_token_fixture,
    ):
        """Отозванный refresh токен (is_revoked=True) не должен проходить валидацию -> 401/404."""
        token = await create_refresh_token_fixture(
            new_refresh_token=CreateRefreshTokenFixtureDTO(is_revoked=True)
        )
        response = await client_for_tests.post(
            "/auth/refresh_tokens",
            json=RefreshTokenRequest(refresh_token=token.token).model_dump(),
        )
        assert response.status_code in (401, 404)

    @pytest.mark.asyncio
    async def test_refresh_tokens_inactive_user_fails(
        self,
        client_for_tests,
        create_user_fixture,
        create_refresh_token_fixture,
    ):
        """Обновление токена для неактивного пользователя отклоняется."""
        user, _ = await create_user_fixture(
            new_user=CreateUserFixtureDTO(
                is_active=False,
            )
        )
        token = await create_refresh_token_fixture(
            new_refresh_token=CreateRefreshTokenFixtureDTO(user_id=user.id)
        )
        response = await client_for_tests.post(
            "/auth/refresh_tokens",
            json=RefreshTokenRequest(refresh_token=token.token).model_dump(),
        )
        assert response.status_code in (400, 401, 403)


class TestsGoogleOAuth:

    def test_resolve_redirect_uri_allowlist(self, config_fix, app_fastapi):
        service = GoogleOAuthService(config=config_fix, redis=app_fastapi.state.redis)
        cases = [
            ("https", "rope-pro-line.com", {"X-Forwarded-Proto": "https"}, "https://rope-pro-line.com/api/auth/google/callback"),
            ("https", "www.rope-pro-line.com", {"X-Forwarded-Proto": "https"}, "https://www.rope-pro-line.com/api/auth/google/callback"),
            ("http", "localhost:8080", {"X-Forwarded-Host": "localhost"}, "http://localhost:8080/api/auth/google/callback"),
            ("http", "localhost:8018", {}, "http://localhost:8018/auth/google/callback"),
        ]
        for scheme, host, headers, expected in cases:
            req = _make_request(scheme=scheme, host=host, headers=headers)
            assert service.resolve_redirect_uri(req) == expected

        with pytest.raises(GoogleOAuthNotConfigured):
            service.resolve_redirect_uri(_make_request("https", "evil.example.com"))

    @pytest.mark.asyncio
    async def test_google_pkce_flow_creates_user_and_uses_onetime_exchange_code(
        self,
        app_fastapi,
        client_for_tests,
        config_fix,
    ):
        fake_google = FakeGoogleOAuthService(
            config=config_fix,
            redis=app_fastapi.state.redis,
            user_info=GoogleUserInfo(
                sub="google-sub-12345",
                email="google.buyer@example.de",
                email_verified=True,
                full_name="Hans Meyer",
            ),
        )
        app_fastapi.dependency_overrides[get_google_oauth_service] = lambda: fake_google
        try:
            login_res = await client_for_tests.get(
                "/auth/google/login",
                params={"account_type": "b2b", "next": "https://evil.com/phish", "lang": "de"},
                headers={"Host": "localhost:8080"},
                follow_redirects=False,
            )
            assert login_res.status_code == 302
            assert login_res.headers["cache-control"] == "no-store"
            google_url = urlparse(login_res.headers["location"])
            assert google_url.netloc == "accounts.google.com"
            qs = parse_qs(google_url.query)
            assert qs["redirect_uri"] == ["http://localhost:8080/api/auth/google/callback"]
            assert qs["code_challenge_method"] == ["S256"]
            state = qs["state"][0]

            callback_res = await client_for_tests.get(
                "/auth/google/callback",
                params={"code": "fake-auth-code", "state": state},
                headers={"Host": "localhost:8080"},
                follow_redirects=False,
            )
            assert callback_res.status_code == 302
            location = callback_res.headers["location"]
            assert "access_token" not in location
            assert "refresh_token" not in location
            cb_qs = parse_qs(urlparse(location).query)
            exchange_code = cb_qs["google_code"][0]

            # Обмен одноразового кода на токены (до replay-проверки, т.к. неуспешный callback очищает binding cookie)
            exchange_res = await client_for_tests.post(
                "/auth/google/exchange",
                json={"code": exchange_code},
            )
            assert exchange_res.status_code == 200
            exchanged = GoogleExchangeResponse.model_validate(exchange_res.json())
            assert exchanged.is_new_user is True
            assert exchanged.user.email == "google.buyer@example.de"
            assert exchanged.user.account_type == AccountType.B2B
            assert exchanged.user.email_verified is True
            assert exchanged.user.has_password is False
            assert exchanged.user.google_linked is True
            assert "hashed_password" not in exchange_res.json()["user"]
            assert "google_sub" not in exchange_res.json()["user"]
            assert exchanged.user.full_name == "Hans Meyer"
            assert exchanged.next_url == "/account/"

            # Повторный обмен того же кода запрещён
            second_exchange = await client_for_tests.post(
                "/auth/google/exchange",
                json={"code": exchange_code},
            )
            assert second_exchange.status_code == 401

            # Повторное использование state должно отклоняться
            replay_res = await client_for_tests.get(
                "/auth/google/callback",
                params={"code": "fake-auth-code", "state": state},
                headers={"Host": "localhost:8080"},
                follow_redirects=False,
            )
            assert replay_res.status_code == 302
            assert "google_error=invalid_state" in replay_res.headers["location"]
        finally:
            app_fastapi.dependency_overrides.pop(get_google_oauth_service, None)

    @pytest.mark.asyncio
    async def test_google_linking_unverified_local_account_resets_password_and_revokes_tokens(
        self,
        session_db,
        app_fastapi,
        client_for_tests,
        config_fix,
    ):
        reg_res = await client_for_tests.post(
            "/auth/register",
            json={"email": "victim@gmail.com", "password": "squatter_password_123"},
        )
        assert reg_res.status_code == 201
        squatter_auth = AuthResponse.model_validate(reg_res.json())
        assert squatter_auth.user.has_password is True
        assert squatter_auth.user.google_linked is False

        fake_google = FakeGoogleOAuthService(
            config=config_fix,
            redis=app_fastapi.state.redis,
            user_info=GoogleUserInfo(
                sub="google-sub-victim",
                email="victim@gmail.com",
                email_verified=True,
                full_name="Real Owner",
            ),
        )
        app_fastapi.dependency_overrides[get_google_oauth_service] = lambda: fake_google
        try:
            login_res = await client_for_tests.get(
                "/auth/google/login",
                headers={"Host": "localhost:8080"},
                follow_redirects=False,
            )
            state = parse_qs(urlparse(login_res.headers["location"]).query)["state"][0]
            cb_res = await client_for_tests.get(
                "/auth/google/callback",
                params={"code": "fake-code", "state": state},
                headers={"Host": "localhost:8080"},
                follow_redirects=False,
            )
            exchange_code = parse_qs(urlparse(cb_res.headers["location"]).query)["google_code"][0]
            exchange_res = await client_for_tests.post("/auth/google/exchange", json={"code": exchange_code})
            assert exchange_res.status_code == 200
            owner_auth = GoogleExchangeResponse.model_validate(exchange_res.json())
            assert owner_auth.is_new_user is False
            assert owner_auth.user.id == squatter_auth.user.id
            assert owner_auth.user.email_verified is True
            assert owner_auth.user.has_password is False
            assert owner_auth.user.google_linked is True

            # Пароль сквоттера сброшен, старый refresh-токен отозван
            old_login = await client_for_tests.post(
                "/auth/login",
                data={"username": "victim@gmail.com", "password": "squatter_password_123"},
            )
            assert old_login.status_code == 401

            old_refresh = await client_for_tests.post(
                "/auth/refresh_tokens",
                json={"refresh_token": squatter_auth.refresh_token},
            )
            assert old_refresh.status_code in (401, 404)

            user_db = (await session_db.execute(select(User).where(User.id == squatter_auth.user.id))).scalar_one()
            assert user_db.hashed_password is None
            assert user_db.google_sub == "google-sub-victim"
        finally:
            app_fastapi.dependency_overrides.pop(get_google_oauth_service, None)

    @pytest.mark.asyncio
    async def test_google_login_forbidden_for_admin_and_unverified_google_email(
        self,
        app_fastapi,
        client_for_tests,
        config_fix,
        create_user_fixture,
    ):
        admin, _ = await create_user_fixture(
            new_user=CreateUserFixtureDTO(email="admin@rope-pro-line.com", role=UserRole.ADMIN)
        )
        fake_google = FakeGoogleOAuthService(
            config=config_fix,
            redis=app_fastapi.state.redis,
            user_info=GoogleUserInfo(
                sub="google-sub-admin",
                email=admin.email,
                email_verified=True,
            ),
        )
        app_fastapi.dependency_overrides[get_google_oauth_service] = lambda: fake_google
        try:
            login_res = await client_for_tests.get(
                "/auth/google/login",
                headers={"Host": "localhost:8080"},
                follow_redirects=False,
            )
            state = parse_qs(urlparse(login_res.headers["location"]).query)["state"][0]
            cb_res = await client_for_tests.get(
                "/auth/google/callback",
                params={"code": "fake-code", "state": state},
                headers={"Host": "localhost:8080"},
                follow_redirects=False,
            )
            assert "google_error=google_forbidden" in cb_res.headers["location"]

            fake_google.fake_error = GoogleEmailNotVerified("Not verified")
            login_res2 = await client_for_tests.get(
                "/auth/google/login",
                headers={"Host": "localhost:8080"},
                follow_redirects=False,
            )
            state2 = parse_qs(urlparse(login_res2.headers["location"]).query)["state"][0]
            cb_res2 = await client_for_tests.get(
                "/auth/google/callback",
                params={"code": "fake-code", "state": state2},
                headers={"Host": "localhost:8080"},
                follow_redirects=False,
            )
            assert "google_error=email_not_verified" in cb_res2.headers["location"]
        finally:
            app_fastapi.dependency_overrides.pop(get_google_oauth_service, None)

    @pytest.mark.asyncio
    async def test_google_login_csrf_blocked_without_matching_binding_cookie(
        self,
        app_fastapi,
        client_for_tests,
        config_fix,
    ):
        from src.modules.auth.google_oauth_service import OAUTH_BINDING_COOKIE_NAME

        fake_google = FakeGoogleOAuthService(
            config=config_fix,
            redis=app_fastapi.state.redis,
            user_info=GoogleUserInfo(
                sub="google-sub-csrf-victim",
                email="csrf.check@example.de",
                email_verified=True,
                full_name="CSRF Test",
            ),
        )
        app_fastapi.dependency_overrides[get_google_oauth_service] = lambda: fake_google
        try:
            login_res = await client_for_tests.get(
                "/auth/google/login",
                headers={"Host": "localhost:8080"},
                follow_redirects=False,
            )
            assert login_res.status_code == 302
            assert OAUTH_BINDING_COOKIE_NAME in login_res.cookies
            state = parse_qs(urlparse(login_res.headers["location"]).query)["state"][0]

            # Victim opens attacker's callback URL without attacker's binding cookie
            client_for_tests.cookies.clear()
            cb_no_cookie = await client_for_tests.get(
                "/auth/google/callback",
                params={"code": "fake-code", "state": state},
                headers={"Host": "localhost:8080"},
                follow_redirects=False,
            )
            assert cb_no_cookie.status_code == 302
            assert "google_error=invalid_state" in cb_no_cookie.headers["location"]

            # Even if attacker completes callback and sends google_code to victim, exchange fails
            login_res2 = await client_for_tests.get(
                "/auth/google/login",
                headers={"Host": "localhost:8080"},
                follow_redirects=False,
            )
            state2 = parse_qs(urlparse(login_res2.headers["location"]).query)["state"][0]
            cb_res2 = await client_for_tests.get(
                "/auth/google/callback",
                params={"code": "fake-code", "state": state2},
                headers={"Host": "localhost:8080"},
                follow_redirects=False,
            )
            exchange_code = parse_qs(urlparse(cb_res2.headers["location"]).query)["google_code"][0]
            assert OAUTH_BINDING_COOKIE_NAME in cb_res2.cookies

            client_for_tests.cookies.clear()
            exchange_no_cookie = await client_for_tests.post(
                "/auth/google/exchange",
                json={"code": exchange_code},
            )
            assert exchange_no_cookie.status_code == 401
        finally:
            app_fastapi.dependency_overrides.pop(get_google_oauth_service, None)


class TestsPasswordReset:

    @pytest.mark.asyncio
    async def test_forgot_and_reset_password_flow(
        self,
        session_db,
        app_fastapi,
        client_for_tests,
    ):
        email_sender = CapturingEmailSender()
        app_fastapi.dependency_overrides[get_email_sender_service] = lambda: email_sender
        try:
            reg_res = await client_for_tests.post(
                "/auth/register",
                json={"email": "reset@example.de", "password": "OldPassword123", "preferred_language": "ru"},
            )
            assert reg_res.status_code == 201
            auth = AuthResponse.model_validate(reg_res.json())

            # Несуществующий email -> тот же 200 OK, письмо не отправляется
            unknown_res = await client_for_tests.post(
                "/auth/forgot-password",
                json={"email": "nobody@example.de"},
            )
            assert unknown_res.status_code == 200
            ForgotPasswordResponse.model_validate(unknown_res.json())
            assert len(email_sender.sent) == 0

            # Существующий email -> письмо отправлено, в БД хранится только SHA-256 хеш
            forgot_res = await client_for_tests.post(
                "/auth/forgot-password",
                json={"email": "RESET@example.de"},
            )
            assert forgot_res.status_code == 200
            assert ForgotPasswordResponse.model_validate(forgot_res.json()).detail == unknown_res.json()["detail"]
            assert len(email_sender.sent) == 1
            assert "Сброс пароля" in email_sender.sent[0]["subject"]

            match = re.search(r"token=([A-Za-z0-9\-_]+)", email_sender.sent[0]["body"])
            assert match is not None
            raw_token = match.group(1)

            db_token = (
                await session_db.execute(
                    select(PasswordResetToken).where(PasswordResetToken.user_id == auth.user.id)
                )
            ).scalar_one()
            assert db_token.token_hash != raw_token
            assert db_token.token_hash == hashlib.sha256(raw_token.encode("utf-8")).hexdigest()

            # Cooldown блокирует мгновенный повторный спам
            cooldown_res = await client_for_tests.post(
                "/auth/forgot-password",
                json={"email": "reset@example.de"},
            )
            assert cooldown_res.status_code == 200
            assert len(email_sender.sent) == 1

            # Сброс пароля
            reset_res = await client_for_tests.post(
                "/auth/reset-password",
                json={
                    "token": raw_token,
                    "new_password": "BrandNewPassword456",
                    "confirm_password": "BrandNewPassword456",
                },
            )
            assert reset_res.status_code == 200
            ResetPasswordResponse.model_validate(reset_res.json())

            # Повторное использование токена запрещено
            reuse_res = await client_for_tests.post(
                "/auth/reset-password",
                json={"token": raw_token, "new_password": "AnotherPassword789"},
            )
            assert reuse_res.status_code == 400

            # Старый refresh-токен отозван, email_verified стал True
            old_refresh = await client_for_tests.post(
                "/auth/refresh_tokens",
                json={"refresh_token": auth.refresh_token},
            )
            assert old_refresh.status_code in (401, 404)

            user_db = (await session_db.execute(select(User).where(User.id == auth.user.id))).scalar_one()
            assert user_db.email_verified is True

            # Новый пароль работает, старый нет
            old_login = await client_for_tests.post(
                "/auth/login",
                data={"username": "reset@example.de", "password": "OldPassword123"},
            )
            assert old_login.status_code == 401
            new_login = await client_for_tests.post(
                "/auth/login",
                data={"username": "reset@example.de", "password": "BrandNewPassword456"},
            )
            assert new_login.status_code == 200
        finally:
            app_fastapi.dependency_overrides.pop(get_email_sender_service, None)

    @pytest.mark.asyncio
    async def test_expired_reset_token_rejected(
        self,
        client_for_tests,
        create_user_fixture,
        create_password_reset_token_fixture,
    ):
        user, _ = await create_user_fixture()
        raw_token = "expired-test-token"
        await create_password_reset_token_fixture(
            CreatePasswordResetTokenFixtureDTO(
                user_id=user.id,
                token_hash=hashlib.sha256(raw_token.encode("utf-8")).hexdigest(),
                expires_at=datetime.now(UTC) - timedelta(minutes=5),
            )
        )

        res = await client_for_tests.post(
            "/auth/reset-password",
            json={"token": raw_token, "new_password": "NewPassword123"},
        )
        assert res.status_code == 400

    @pytest.mark.asyncio
    async def test_google_user_reset_password_sets_has_password_and_keeps_google_linked(
        self,
        app_fastapi,
        client_for_tests,
        config_fix,
    ):
        fake_google = FakeGoogleOAuthService(
            config=config_fix,
            redis=app_fastapi.state.redis,
            user_info=GoogleUserInfo(
                sub="google-sub-set-password",
                email="google.setpw@example.de",
                email_verified=True,
                full_name="Anna Weber",
            ),
        )
        email_sender = CapturingEmailSender()
        app_fastapi.dependency_overrides[get_google_oauth_service] = lambda: fake_google
        app_fastapi.dependency_overrides[get_email_sender_service] = lambda: email_sender
        try:
            login_res = await client_for_tests.get(
                "/auth/google/login",
                headers={"Host": "localhost:8080"},
                follow_redirects=False,
            )
            state = parse_qs(urlparse(login_res.headers["location"]).query)["state"][0]
            cb_res = await client_for_tests.get(
                "/auth/google/callback",
                params={"code": "fake-code", "state": state},
                headers={"Host": "localhost:8080"},
                follow_redirects=False,
            )
            exchange_code = parse_qs(urlparse(cb_res.headers["location"]).query)["google_code"][0]
            exchange_res = await client_for_tests.post("/auth/google/exchange", json={"code": exchange_code})
            assert exchange_res.status_code == 200
            google_auth = GoogleExchangeResponse.model_validate(exchange_res.json())
            assert google_auth.user.has_password is False
            assert google_auth.user.google_linked is True

            # Устанавливаем локальный пароль через forgot-password -> reset-password
            forgot_res = await client_for_tests.post(
                "/auth/forgot-password",
                json={"email": "google.setpw@example.de"},
            )
            assert forgot_res.status_code == 200
            assert len(email_sender.sent) == 1
            match = re.search(r"token=([A-Za-z0-9\-_]+)", email_sender.sent[0]["body"])
            assert match is not None
            raw_token = match.group(1)

            reset_res = await client_for_tests.post(
                "/auth/reset-password",
                json={
                    "token": raw_token,
                    "new_password": "LocalPassword123",
                    "confirm_password": "LocalPassword123",
                },
            )
            assert reset_res.status_code == 200
            ResetPasswordResponse.model_validate(reset_res.json())

            login_pw_res = await client_for_tests.post(
                "/auth/login",
                data={"username": "google.setpw@example.de", "password": "LocalPassword123"},
            )
            assert login_pw_res.status_code == 200
            access_token = login_pw_res.json()["access_token"]

            me_res = await client_for_tests.get(
                "/users/me",
                headers={"Authorization": f"Bearer {access_token}"},
            )
            assert me_res.status_code == 200
            assert "hashed_password" not in me_res.json()
            assert "google_sub" not in me_res.json()
            me = UserResponse.model_validate(me_res.json())
            assert me.has_password is True
            assert me.google_linked is True
        finally:
            app_fastapi.dependency_overrides.pop(get_google_oauth_service, None)
            app_fastapi.dependency_overrides.pop(get_email_sender_service, None)
