import logging
from typing import Optional

from fastapi import APIRouter, BackgroundTasks, Depends, Query, Request, Response
from fastapi.responses import RedirectResponse
from fastapi.security import OAuth2PasswordRequestForm
from starlette import status

from src.core.config import Config
from src.core.rate_limit import get_real_client_ip, limiter
from src.modules.auth.auth_service import AuthService
from src.modules.auth.depends import (
    get_auth_service,
    get_current_user,
    get_google_oauth_service,
    get_token_service,
)
from src.modules.auth.exception import (
    GoogleAuthForbidden,
    GoogleEmailNotVerified,
    GoogleOAuthNotConfigured,
    GoogleOAuthStateInvalid,
    InvalidGoogleToken,
    UserInactive,
)
from src.modules.auth.google_oauth_service import (
    OAUTH_BINDING_COOKIE_NAME,
    GoogleOAuthService,
)
from src.modules.auth.models_dto import (
    AuthResponse,
    ForgotPasswordRequest,
    ForgotPasswordResponse,
    GoogleExchangeRequest,
    GoogleExchangeResponse,
    LogoutRequest,
    LogoutResponse,
    RefreshTokenRequest,
    ResetPasswordRequest,
    ResetPasswordResponse,
    TokenResponse,
)
from src.modules.auth.token_service import TokenService
from src.modules.depends import get_config
from src.modules.users.models import AccountType
from src.modules.users.models_dto import RegisterUserRequestDTO, UserDTO

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/auth", tags=["Authentication"])


def _safe_redirect(url: str) -> RedirectResponse:
    return RedirectResponse(
        url=url,
        status_code=status.HTTP_302_FOUND,
        headers={
            "Cache-Control": "no-store",
            "Referrer-Policy": "no-referrer",
        },
    )


def _is_secure_cookie(config: Config) -> bool:
    return config.env.mode.upper() in ("PROD", "PRODUCTION")


def _set_oauth_binding_cookie(
    response: Response,
    raw_token: str,
    max_age: int,
    config: Config,
) -> None:
    response.set_cookie(
        key=OAUTH_BINDING_COOKIE_NAME,
        value=raw_token,
        max_age=max_age,
        httponly=True,
        samesite="lax",
        secure=_is_secure_cookie(config),
        path="/",
    )


def _clear_oauth_binding_cookie(response: Response, config: Config) -> None:
    response.delete_cookie(
        key=OAUTH_BINDING_COOKIE_NAME,
        httponly=True,
        samesite="lax",
        secure=_is_secure_cookie(config),
        path="/",
    )


@router.post("/register", response_model=AuthResponse, status_code=status.HTTP_201_CREATED)
@limiter.limit("5/hour")
async def register_user(
    request: Request,
    data: RegisterUserRequestDTO,
    auth_service: AuthService = Depends(get_auth_service),
):
    """
    Регистрация B2C/B2B пользователя с автоматической авторизацией.
    :raises UserAlreadyExists: 409 Если email или username заняты
    :raises CaptchaVerificationError: 400 Если не пройдена проверка Turnstile
    """
    client_ip = get_real_client_ip(request)
    return await auth_service.register(data=data, ip=client_ip)


@router.post("/login", response_model=TokenResponse, status_code=status.HTTP_200_OK)
@limiter.limit("15/minute")
async def login(
    request: Request,
    form_data: OAuth2PasswordRequestForm = Depends(),
    auth_service: AuthService = Depends(get_auth_service),
):
    client_ip = get_real_client_ip(request)
    return await auth_service.login(
        username=form_data.username,
        password=form_data.password,
        ip=client_ip,
    )


@router.post("/refresh_tokens", response_model=TokenResponse, status_code=status.HTTP_200_OK)
@limiter.limit("20/minute")
async def refresh_tokens(
    request: Request,
    token: RefreshTokenRequest,
    token_service: TokenService = Depends(get_token_service),
):
    return await token_service.refresh_tokens(token.refresh_token)


@router.post("/logout", response_model=LogoutResponse, status_code=status.HTTP_200_OK)
async def logout(
    request: Request,
    token: LogoutRequest,
    current_user: UserDTO = Depends(get_current_user),  # проверка на наличие прав
    token_service: TokenService = Depends(get_token_service),
):
    """Удаляет refresh токен только текущего пользователя и отзывает jti access-токена."""
    auth_header = request.headers.get("Authorization", "")
    access_token = (
        auth_header[7:].strip()
        if auth_header.lower().startswith("bearer ")
        else None
    )
    return await token_service.logout(
        token.refresh_token,
        user_id=current_user.id,
        access_token=access_token,
    )


@router.get("/google/login", status_code=status.HTTP_302_FOUND)
@limiter.limit("20/minute")
async def google_login(
    request: Request,
    account_type: AccountType = Query(default=AccountType.B2C),
    next_url: Optional[str] = Query(default="/account/", alias="next"),
    lang: Optional[str] = Query(default=None, max_length=10),
    google_oauth_service: GoogleOAuthService = Depends(get_google_oauth_service),
    config: Config = Depends(get_config),
):
    """Инициирует OAuth 2.0 Authorization Code + PKCE поток через Google."""
    redirect_uri = google_oauth_service.resolve_redirect_uri(request)
    safe_account_type = account_type if account_type in (AccountType.B2C, AccountType.B2B) else AccountType.B2C
    binding_token = GoogleOAuthService.generate_binding_token()
    auth_url = await google_oauth_service.create_authorization_url(
        redirect_uri=redirect_uri,
        binding_token_hash=GoogleOAuthService.hash_binding_token(binding_token),
        account_type=safe_account_type,
        next_path=next_url,
        lang=lang,
    )
    response = _safe_redirect(auth_url)
    _set_oauth_binding_cookie(
        response=response,
        raw_token=binding_token,
        max_age=config.google_oauth.state_ttl_seconds,
        config=config,
    )
    return response


@router.get("/google/callback", status_code=status.HTTP_302_FOUND)
@limiter.limit("20/minute")
async def google_callback(
    request: Request,
    code: Optional[str] = Query(default=None),
    state: Optional[str] = Query(default=None),
    error: Optional[str] = Query(default=None),
    google_oauth_service: GoogleOAuthService = Depends(get_google_oauth_service),
    auth_service: AuthService = Depends(get_auth_service),
    config: Config = Depends(get_config),
):
    """
    Обрабатывает редирект от Google.
    Не передаёт JWT в URL — вместо этого выдаёт одноразовый exchange code (TTL 60 сек).
    """
    fallback_origin = config.google_oauth.default_frontend_url
    try:
        resolved_redirect = google_oauth_service.resolve_redirect_uri(request)
        fallback_origin = google_oauth_service.extract_frontend_origin(resolved_redirect)
    except GoogleOAuthNotConfigured:
        pass

    if error:
        safe_error = "access_denied" if error == "access_denied" else "oauth_error"
        response = _safe_redirect(
            google_oauth_service.build_frontend_redirect_url(
                fallback_origin, {"google_error": safe_error}
            )
        )
        _clear_oauth_binding_cookie(response=response, config=config)
        return response

    frontend_origin = fallback_origin
    try:
        binding_token = request.cookies.get(OAUTH_BINDING_COOKIE_NAME)
        state_payload = await google_oauth_service.consume_state(
            state,
            binding_token=binding_token,
        )
        redirect_uri = str(state_payload["redirect_uri"])
        frontend_origin = google_oauth_service.extract_frontend_origin(redirect_uri)

        if not code:
            raise InvalidGoogleToken("Missing authorization code")

        user_info = await google_oauth_service.exchange_code_for_user_info(
            code=code,
            code_verifier=str(state_payload["code_verifier"]),
            redirect_uri=redirect_uri,
            expected_nonce=str(state_payload.get("nonce") or ""),
        )

        raw_type = state_payload.get("account_type", AccountType.B2C.value)
        account_type = AccountType.B2B if raw_type == AccountType.B2B.value else AccountType.B2C
        user_dto, is_new_user = await auth_service.authenticate_with_google_user(
            info=user_info,
            account_type=account_type,
            preferred_language=state_payload.get("lang"),
        )

        next_url = google_oauth_service.build_safe_next_path(state_payload.get("next_url"))
        exchange_payload = {
            "user_id": user_dto.id,
            "is_new_user": is_new_user,
            "next_url": next_url,
        }
        exchange_binding_token = GoogleOAuthService.generate_binding_token()
        exchange_code = await google_oauth_service.store_exchange_payload(
            exchange_payload,
            binding_token_hash=GoogleOAuthService.hash_binding_token(exchange_binding_token),
        )
        response = _safe_redirect(
            google_oauth_service.build_frontend_redirect_url(
                frontend_origin, {"google_code": exchange_code}
            )
        )
        _set_oauth_binding_cookie(
            response=response,
            raw_token=exchange_binding_token,
            max_age=config.google_oauth.exchange_code_ttl_seconds,
            config=config,
        )
        return response
    except GoogleOAuthStateInvalid:
        error_code = "invalid_state"
    except GoogleEmailNotVerified:
        error_code = "email_not_verified"
    except GoogleAuthForbidden:
        error_code = "google_forbidden"
    except UserInactive:
        error_code = "account_inactive"
    except (InvalidGoogleToken, GoogleOAuthNotConfigured):
        error_code = "google_auth_failed"
    except Exception as e:
        logger.error("Unexpected error in Google OAuth callback: %s", e, exc_info=True)
        error_code = "google_auth_failed"

    response = _safe_redirect(
        google_oauth_service.build_frontend_redirect_url(
            frontend_origin, {"google_error": error_code}
        )
    )
    _clear_oauth_binding_cookie(response=response, config=config)
    return response


@router.post("/google/exchange", response_model=GoogleExchangeResponse, status_code=status.HTTP_200_OK)
@limiter.limit("20/minute")
async def google_exchange(
    request: Request,
    response: Response,
    data: GoogleExchangeRequest,
    google_oauth_service: GoogleOAuthService = Depends(get_google_oauth_service),
    auth_service: AuthService = Depends(get_auth_service),
    token_service: TokenService = Depends(get_token_service),
    config: Config = Depends(get_config),
):
    """Обменивает одноразовый google_code на access/refresh токены и профиль пользователя."""
    binding_token = request.cookies.get(OAUTH_BINDING_COOKIE_NAME)
    payload = await google_oauth_service.consume_exchange_payload(
        data.code,
        binding_token=binding_token,
    )
    _clear_oauth_binding_cookie(response=response, config=config)
    if "user_id" in payload:
        user = await auth_service.users_service.get_user_by_id(int(payload["user_id"]))
        if user is None:
            raise InvalidGoogleToken("User not found")
        if not user.is_active:
            raise UserInactive("User account is inactive.")
        tokens = await token_service.create_token_response(
            user_id=user.id,
            token_version=user.token_version,
        )
        from src.modules.users.models_dto import UserResponse
        return GoogleExchangeResponse(
            access_token=tokens.access_token,
            refresh_token=tokens.refresh_token,
            token_type=tokens.token_type,
            user=UserResponse.model_validate(user),
            is_new_user=bool(payload.get("is_new_user", False)),
            next_url=str(payload.get("next_url", "/account/")),
        )
    return GoogleExchangeResponse.model_validate(payload)


@router.post("/forgot-password", response_model=ForgotPasswordResponse, status_code=status.HTTP_200_OK)
@limiter.limit("3/15minute")
async def forgot_password(
    request: Request,
    background_tasks: BackgroundTasks,
    data: ForgotPasswordRequest,
    auth_service: AuthService = Depends(get_auth_service),
    google_oauth_service: GoogleOAuthService = Depends(get_google_oauth_service),
):
    """Отправляет временную ссылку для сброса пароля. Всегда возвращает одинаковый ответ 200."""
    client_ip = get_real_client_ip(request)
    frontend_origin = None
    try:
        matched_redirect = google_oauth_service.resolve_redirect_uri(request)
        frontend_origin = google_oauth_service.extract_frontend_origin(matched_redirect)
    except GoogleOAuthNotConfigured:
        pass
    return await auth_service.request_password_reset(
        data=data,
        ip=client_ip,
        frontend_origin=frontend_origin,
        background_tasks=background_tasks,
    )


@router.post("/reset-password", response_model=ResetPasswordResponse, status_code=status.HTTP_200_OK)
@limiter.limit("5/minute")
async def reset_password(
    request: Request,
    data: ResetPasswordRequest,
    auth_service: AuthService = Depends(get_auth_service),
):
    """Сбрасывает пароль по временной одноразовой ссылке."""
    client_ip = get_real_client_ip(request)
    return await auth_service.reset_password(data=data, ip=client_ip)
