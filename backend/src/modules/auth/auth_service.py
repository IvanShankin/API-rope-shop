import asyncio
import hashlib
import logging
import secrets
import threading
from datetime import datetime, timedelta, UTC

from fastapi import BackgroundTasks
from sqlalchemy.exc import IntegrityError

from src.core.config import Config
from src.modules.auth.captcha_service import CaptchaService
from src.modules.auth.exception import (
    GoogleAuthForbidden,
    GoogleEmailNotVerified,
    InvalidCredentials,
    InvalidResetToken,
    UserInactive,
)
from src.modules.auth.login_guard import LoginGuard
from src.modules.auth.models_dto import (
    AuthResponse,
    ForgotPasswordRequest,
    ForgotPasswordResponse,
    GoogleUserInfo,
    ResetPasswordRequest,
    ResetPasswordResponse,
    TokenResponse,
)
from src.modules.auth.password_reset_templates import (
    render_password_reset_email,
    resolve_reset_language,
)
from src.modules.auth.repository import PasswordResetTokenRepository
from src.modules.auth.token_service import TokenService
from src.modules.base.exception import ServiceException
from src.modules.senders.email_service import EmailSenderService
from src.modules.users.exception import UserNotFound
from src.modules.users.models import AccountType, UserRole
from src.modules.users.models_dto import RegisterUserRequestDTO, UserDTO, UserResponse
from src.modules.users.service import UsersService

logger = logging.getLogger(__name__)

_DUMMY_HASH_LOCK = threading.Lock()
_DUMMY_PASSWORD_HASH: str | None = None


def _sha256_hex(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def _get_or_init_dummy_hash(hash_fn) -> str:
    global _DUMMY_PASSWORD_HASH
    if _DUMMY_PASSWORD_HASH is None:
        with _DUMMY_HASH_LOCK:
            if _DUMMY_PASSWORD_HASH is None:
                _DUMMY_PASSWORD_HASH = hash_fn(secrets.token_urlsafe(32))
    return _DUMMY_PASSWORD_HASH


class AuthService:

    def __init__(
        self,
        users_service: UsersService,
        token_service: TokenService,
        config: Config | None = None,
        login_guard: LoginGuard | None = None,
        captcha_service: CaptchaService | None = None,
        password_reset_repo: PasswordResetTokenRepository | None = None,
        email_sender: EmailSenderService | None = None,
    ):
        self.users_service = users_service
        self.token_service = token_service
        self.config = config
        self.login_guard = login_guard
        self.captcha_service = captcha_service
        self.password_reset_repo = password_reset_repo
        self.email_sender = email_sender

    async def _get_dummy_password_hash(self) -> str:
        return await asyncio.to_thread(
            _get_or_init_dummy_hash,
            self.users_service._get_hash_password,
        )

    async def get_current_user(
        self,
        token: str,
    ) -> UserDTO:
        """
        :raises InvalidJWTToken: невалидный или отозванный токен
        :raises UserNotFound:
        :raises UserInactive: пользователь деактивирован
        """
        claims = self.token_service.decode_access_token_claims(token)
        if await self.token_service.is_jti_revoked(claims.get("jti")):
            raise InvalidJWTToken()

        result = await self.users_service.get_user_by_id(claims["user_id"])

        if not result:
            raise UserNotFound()

        if not result.is_active:
            raise UserInactive("User account is inactive.")

        if claims.get("token_version") is not None and claims["token_version"] != result.token_version:
            raise InvalidJWTToken()

        return result

    async def register(
        self,
        data: RegisterUserRequestDTO,
        ip: str = "unknown",
    ) -> AuthResponse:
        if self.captcha_service is not None:
            await self.captcha_service.verify_turnstile(data.captcha_token, remote_ip=ip)

        now = datetime.now(UTC)
        user = await self.users_service.create_user(
            new_user=data,
            last_login_at=now,
        )
        tokens = await self.token_service.create_token_response(
            user_id=user.id,
            token_version=user.token_version,
        )
        return AuthResponse(
            access_token=tokens.access_token,
            refresh_token=tokens.refresh_token,
            token_type=tokens.token_type,
            user=UserResponse.model_validate(user),
            is_new_user=True,
        )

    async def login(
        self,
        username: str,
        password: str,
        ip: str = "unknown",
    ) -> TokenResponse:
        identifier = username.strip()
        guard_id = identifier.lower()

        if self.login_guard is not None:
            await self.login_guard.ensure_not_locked(ip=ip, identifier=guard_id)

        user = await self.users_service.get_user_by_username_or_email(identifier)

        if not user or not user.hashed_password:
            # Выравниваем время ответа, чтобы усложнить перебор существующих email
            dummy_hash = await self._get_dummy_password_hash()
            await asyncio.to_thread(self.users_service.verify_password, password, dummy_hash)
            if self.login_guard is not None:
                await self.login_guard.record_failure(ip=ip, identifier=guard_id)
            raise InvalidCredentials()

        password_ok = await asyncio.to_thread(
            self.users_service.verify_password, password, user.hashed_password
        )
        if not password_ok:
            if self.login_guard is not None:
                await self.login_guard.record_failure(ip=ip, identifier=guard_id)
            raise InvalidCredentials()

        if not user.is_active:
            raise UserInactive("User account is inactive.")

        if self.login_guard is not None:
            await self.login_guard.reset(ip=ip, identifier=guard_id)

        await self.users_service.update_last_login(user_id=user.id, logged_in_at=datetime.now(UTC))
        return await self.token_service.create_token_response(
            user_id=user.id,
            token_version=user.token_version,
        )

    async def authenticate_with_google_user(
        self,
        info: GoogleUserInfo,
        account_type: AccountType = AccountType.B2C,
        preferred_language: str | None = None,
    ) -> tuple[UserDTO, bool]:
        """Resolves or links a Google user without minting session tokens (minted on /google/exchange)."""
        if not info.email_verified:
            raise GoogleEmailNotVerified("Google email is not verified.")

        now = datetime.now(UTC)
        normalized_email = str(info.email).strip().lower()

        existing = await self.users_service.get_user_by_google_sub(info.sub)
        if existing is not None:
            if existing.role == UserRole.ADMIN:
                raise GoogleAuthForbidden("Google sign-in is not allowed for admin accounts.")
            if not existing.is_active:
                raise UserInactive("User account is inactive.")
            await self.users_service.update_last_login(user_id=existing.id, logged_in_at=now)
            refreshed = await self.users_service.get_user_by_id(existing.id) or existing
            return refreshed, False

        existing_by_email = await self.users_service.get_user_by_email(normalized_email)
        if existing_by_email is not None:
            linked = await self._link_google_user_only(existing_by_email, info, now)
            return linked, False

        try:
            user = await self.users_service.create_google_user(
                email=normalized_email,
                google_sub=info.sub,
                account_type=account_type,
                full_name=info.full_name,
                preferred_language=preferred_language,
                last_login_at=now,
            )
            return user, True
        except IntegrityError:
            existing = await self.users_service.get_user_by_google_sub(info.sub)
            if existing is not None:
                if existing.role == UserRole.ADMIN:
                    raise GoogleAuthForbidden("Google sign-in is not allowed for admin accounts.")
                if not existing.is_active:
                    raise UserInactive("User account is inactive.")
                await self.users_service.update_last_login(user_id=existing.id, logged_in_at=now)
                refreshed = await self.users_service.get_user_by_id(existing.id) or existing
                return refreshed, False
            existing_by_email = await self.users_service.get_user_by_email(normalized_email)
            if existing_by_email is not None:
                linked = await self._link_google_user_only(existing_by_email, info, now)
                return linked, False
            raise

    async def _link_google_user_only(
        self,
        user: UserDTO,
        info: GoogleUserInfo,
        now: datetime,
    ) -> UserDTO:
        if user.role == UserRole.ADMIN:
            raise GoogleAuthForbidden("Google sign-in is not allowed for admin accounts.")
        if not user.is_active:
            raise UserInactive("User account is inactive.")
        if user.google_sub and user.google_sub != info.sub:
            raise GoogleAuthForbidden("Account is already linked to a different Google profile.")

        reset_password = not user.email_verified
        try:
            updated = await self.users_service.users_repo.link_google_account(
                user_id=user.id,
                google_sub=info.sub,
                reset_password=reset_password,
                logged_in_at=now,
                full_name_if_empty=info.full_name,
            )
            if reset_password:
                await self.users_service.refresh_token_repo.delete_by_user_id(user.id)
                if self.password_reset_repo is not None:
                    await self.password_reset_repo.invalidate_user_tokens(user.id, now)
            await self.users_service.session_db.commit()
            if updated is not None:
                await self.users_service.session_db.refresh(updated)
        except Exception as e:
            await self.users_service.session_db.rollback()
            logger.error("Google account linking failed for user_id=%s: %s", user.id, type(e).__name__)
            raise ServiceException("Failed to link Google account.") from None
        return UserDTO.model_validate(updated) if updated is not None else user

    async def authenticate_with_google(
        self,
        info: GoogleUserInfo,
        account_type: AccountType = AccountType.B2C,
        preferred_language: str | None = None,
    ) -> AuthResponse:
        if not info.email_verified:
            raise GoogleEmailNotVerified("Google email is not verified.")

        now = datetime.now(UTC)
        normalized_email = str(info.email).strip().lower()

        # 1. Ищем по неизменяемому Google sub
        existing = await self.users_service.get_user_by_google_sub(info.sub)
        if existing is not None:
            return await self._finish_existing_google_login(existing, now)

        # 2. Ищем по нормализованному email
        existing_by_email = await self.users_service.get_user_by_email(normalized_email)
        if existing_by_email is not None:
            return await self._link_and_login_google_user(existing_by_email, info, now)

        # 3. Создаём нового пользователя
        is_new_user = True
        try:
            user = await self.users_service.create_google_user(
                email=normalized_email,
                google_sub=info.sub,
                account_type=account_type,
                full_name=info.full_name,
                preferred_language=preferred_language,
                last_login_at=now,
            )
        except IntegrityError:
            # Гонка при параллельных запросах: пробуем перечитать существующую запись
            existing = await self.users_service.get_user_by_google_sub(info.sub)
            if existing is not None:
                return await self._finish_existing_google_login(existing, now)
            existing_by_email = await self.users_service.get_user_by_email(normalized_email)
            if existing_by_email is not None:
                return await self._link_and_login_google_user(existing_by_email, info, now)
            raise

        tokens = await self.token_service.create_token_response(
            user_id=user.id,
            token_version=user.token_version,
        )
        return AuthResponse(
            access_token=tokens.access_token,
            refresh_token=tokens.refresh_token,
            token_type=tokens.token_type,
            user=UserResponse.model_validate(user),
            is_new_user=is_new_user,
        )

    async def _finish_existing_google_login(
        self,
        user: UserDTO,
        now: datetime,
    ) -> AuthResponse:
        if user.role == UserRole.ADMIN:
            raise GoogleAuthForbidden("Google sign-in is not allowed for admin accounts.")
        if not user.is_active:
            raise UserInactive("User account is inactive.")

        await self.users_service.update_last_login(user_id=user.id, logged_in_at=now)
        refreshed = await self.users_service.get_user_by_id(user.id) or user
        tokens = await self.token_service.create_token_response(
            user_id=user.id,
            token_version=user.token_version,
        )
        return AuthResponse(
            access_token=tokens.access_token,
            refresh_token=tokens.refresh_token,
            token_type=tokens.token_type,
            user=UserResponse.model_validate(refreshed),
            is_new_user=False,
        )

    async def _link_and_login_google_user(
        self,
        user: UserDTO,
        info: GoogleUserInfo,
        now: datetime,
    ) -> AuthResponse:
        if user.role == UserRole.ADMIN:
            raise GoogleAuthForbidden("Google sign-in is not allowed for admin accounts.")
        if not user.is_active:
            raise UserInactive("User account is inactive.")
        if user.google_sub and user.google_sub != info.sub:
            raise GoogleAuthForbidden("Account is already linked to a different Google profile.")

        # Если локальный аккаунт не был подтверждён по почте (риск сквоттинга),
        # сбрасываем его пароль и отзываем все активные refresh-токены в одной транзакции.
        reset_password = not user.email_verified
        try:
            updated = await self.users_service.users_repo.link_google_account(
                user_id=user.id,
                google_sub=info.sub,
                reset_password=reset_password,
                logged_in_at=now,
                full_name_if_empty=info.full_name,
            )
            if reset_password:
                await self.users_service.refresh_token_repo.delete_by_user_id(user.id)
                if self.password_reset_repo is not None:
                    await self.password_reset_repo.invalidate_user_tokens(user.id, now)
            await self.users_service.session_db.commit()
            if updated is not None:
                await self.users_service.session_db.refresh(updated)
        except Exception as e:
            await self.users_service.session_db.rollback()
            logger.error("Google account linking failed for user_id=%s: %s", user.id, type(e).__name__)
            raise ServiceException("Failed to link Google account.") from None

        user_dto = UserDTO.model_validate(updated) if updated is not None else user
        tokens = await self.token_service.create_token_response(
            user_id=user_dto.id,
            token_version=user_dto.token_version,
        )
        return AuthResponse(
            access_token=tokens.access_token,
            refresh_token=tokens.refresh_token,
            token_type=tokens.token_type,
            user=UserResponse.model_validate(user_dto),
            is_new_user=False,
        )

    async def _send_password_reset_email_safe(
        self,
        *,
        user_id: int,
        to_email: str,
        subject: str,
        text_body: str,
        html_body: str,
    ) -> None:
        if self.email_sender is None:
            return
        try:
            await self.email_sender.send_email(
                to_email=to_email,
                subject=subject,
                body=text_body,
                html_body=html_body,
            )
        except Exception as e:
            logger.error("Failed to send password reset email for user_id=%s: %s", user_id, type(e).__name__)

    async def request_password_reset(
        self,
        data: ForgotPasswordRequest,
        ip: str = "unknown",
        frontend_origin: str | None = None,
        background_tasks: BackgroundTasks | None = None,
    ) -> ForgotPasswordResponse:
        generic_response = ForgotPasswordResponse()
        if self.captcha_service is not None:
            await self.captcha_service.verify_turnstile(data.captcha_token, remote_ip=ip)

        normalized_email = str(data.email).strip().lower()
        if self.login_guard is not None:
            allowed = await self.login_guard.acquire_forgot_password_cooldown(normalized_email)
            if not allowed:
                return generic_response

        if self.password_reset_repo is None or self.email_sender is None or self.config is None:
            logger.warning("Password reset requested, but reset repository or email sender is not configured.")
            return generic_response

        user = await self.users_service.get_user_by_email(normalized_email)
        if not user or not user.is_active or user.role == UserRole.ADMIN:
            return generic_response

        expires_minutes = self.config.auth_security.password_reset_token_expire_minutes
        raw_token = secrets.token_urlsafe(32)
        token_hash = _sha256_hex(raw_token)
        expires_at = datetime.now(UTC) + timedelta(minutes=expires_minutes)

        try:
            await self.password_reset_repo.create_token(
                user_id=user.id,
                token_hash=token_hash,
                expires_at=expires_at,
            )
            await self.password_reset_repo.session.commit()
        except Exception as e:
            await self.password_reset_repo.session.rollback()
            logger.error("Failed to persist password reset token for user_id=%s: %s", user.id, type(e).__name__)
            return generic_response

        base_url = (
            self.config.auth_security.frontend_url
            or frontend_origin
            or self.config.google_oauth.default_frontend_url
        ).rstrip("/")
        reset_url = f"{base_url}/auth/?mode=reset&token={raw_token}"
        lang = resolve_reset_language(user.preferred_language, data.lang)
        subject, text_body, html_body = render_password_reset_email(
            company_name=self.config.default_site_settings.company_name,
            reset_url=reset_url,
            expires_minutes=expires_minutes,
            lang=lang,
            localedir=self.config.paths.locales_dir,
        )

        if background_tasks is not None:
            background_tasks.add_task(
                self._send_password_reset_email_safe,
                user_id=user.id,
                to_email=user.email,
                subject=subject,
                text_body=text_body,
                html_body=html_body,
            )
        else:
            await self._send_password_reset_email_safe(
                user_id=user.id,
                to_email=user.email,
                subject=subject,
                text_body=text_body,
                html_body=html_body,
            )

        return generic_response

    async def reset_password(
        self,
        data: ResetPasswordRequest,
        ip: str = "unknown",
    ) -> ResetPasswordResponse:
        if self.password_reset_repo is None:
            raise ServiceException("Password reset repository is not configured")

        token_hash = _sha256_hex(data.token.strip())
        reset_entry = await self.password_reset_repo.get_valid_token_by_hash(token_hash)
        if not reset_entry:
            raise InvalidResetToken()

        user = await self.users_service.get_user_by_id(reset_entry.user_id)
        if not user or not user.is_active or user.role == UserRole.ADMIN:
            raise InvalidResetToken()

        now = datetime.now(UTC)
        new_hashed_password = await asyncio.to_thread(
            self.users_service._get_hash_password, data.new_password
        )

        try:
            marked = await self.password_reset_repo.mark_used(reset_entry.id, now)
            if not marked:
                await self.users_service.session_db.rollback()
                raise InvalidResetToken()

            await self.password_reset_repo.invalidate_user_tokens(user.id, now)
            await self.users_service.users_repo.update_password(user.id, new_hashed_password)
            await self.users_service.users_repo.mark_email_verified(user.id)
            await self.users_service.refresh_token_repo.delete_by_user_id(user.id)
            await self.users_service.session_db.commit()
        except InvalidResetToken:
            raise
        except Exception as e:
            await self.users_service.session_db.rollback()
            logger.error("Password reset failed for user_id=%s: %s", user.id, type(e).__name__)
            raise ServiceException("Failed to reset password.") from None

        if self.login_guard is not None:
            await self.login_guard.reset(ip=ip, identifier=user.email)
            if user.username:
                await self.login_guard.reset(ip=ip, identifier=user.username)

        return ResetPasswordResponse()
