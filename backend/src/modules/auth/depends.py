from fastapi import Depends
from sqlalchemy.ext.asyncio import AsyncSession

from src.core.config import Config
from src.core.database.database import get_db
from src.core.redis import AsyncRedisProtocol
from src.modules.auth.auth_service import AuthService
from src.modules.auth.captcha_service import CaptchaService
from src.modules.auth.google_oauth_service import GoogleOAuthService
from src.modules.auth.login import oauth2_scheme
from src.modules.auth.login_guard import LoginGuard
from src.modules.auth.repository import PasswordResetTokenRepository
from src.modules.auth.token_service import TokenService
from src.modules.depends import get_config, get_redis
from src.modules.refresh_tokens.depends import get_refresh_tokens_service
from src.modules.refresh_tokens.service import RefreshTokensService
from src.modules.senders.depends import get_email_sender_service
from src.modules.senders.email_service import EmailSenderService
from src.modules.users.depends import get_user_service
from src.modules.users.models_dto import UserDTO
from src.modules.users.service import UsersService


def get_token_service(
    config: Config = Depends(get_config),
    user_service: UsersService = Depends(get_user_service),
    refresh_token_service: RefreshTokensService = Depends(get_refresh_tokens_service),
    redis: AsyncRedisProtocol = Depends(get_redis),
) -> TokenService:
    return TokenService(
        config=config,
        users_service=user_service,
        refresh_token_service=refresh_token_service,
        redis=redis,
    )


def get_login_guard(
    config: Config = Depends(get_config),
    redis: AsyncRedisProtocol = Depends(get_redis),
) -> LoginGuard:
    return LoginGuard(redis=redis, config=config)


def get_captcha_service(
    config: Config = Depends(get_config),
) -> CaptchaService:
    return CaptchaService(config=config)


def get_google_oauth_service(
    config: Config = Depends(get_config),
    redis: AsyncRedisProtocol = Depends(get_redis),
) -> GoogleOAuthService:
    return GoogleOAuthService(config=config, redis=redis)


def get_password_reset_repo(
    session: AsyncSession = Depends(get_db),
) -> PasswordResetTokenRepository:
    return PasswordResetTokenRepository(session=session)


def get_auth_service(
    user_service: UsersService = Depends(get_user_service),
    token_service: TokenService = Depends(get_token_service),
    config: Config = Depends(get_config),
    login_guard: LoginGuard = Depends(get_login_guard),
    captcha_service: CaptchaService = Depends(get_captcha_service),
    password_reset_repo: PasswordResetTokenRepository = Depends(get_password_reset_repo),
    email_sender: EmailSenderService = Depends(get_email_sender_service),
) -> AuthService:
    return AuthService(
        users_service=user_service,
        token_service=token_service,
        config=config,
        login_guard=login_guard,
        captcha_service=captcha_service,
        password_reset_repo=password_reset_repo,
        email_sender=email_sender,
    )


async def get_current_user(
    token: str = Depends(oauth2_scheme),
    user_service: AuthService = Depends(get_auth_service),
) -> UserDTO:
    return await user_service.get_current_user(token)
