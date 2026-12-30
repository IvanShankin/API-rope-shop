import logging
from typing import Any
from fastapi import FastAPI
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from slowapi.errors import RateLimitExceeded
from sqlalchemy.exc import IntegrityError
from starlette.responses import JSONResponse

logger = logging.getLogger(__name__)

from src.modules.base.exception import (
    DataAlreadyExists,
    DeleteError,
    HasDependencies,
    NoDataForUpdate,
    NotFoundData,
    ServiceException,
    ValidationError,
)
from src.modules.categories.exception import CategoryValidationError
from src.modules.colors.exception import ColorValidationError
from src.modules.configurator_extra.exception import ConfiguratorExtraValidationError
from src.modules.materials.exception import MaterialValidationError
from src.modules.material_groups.exception import MaterialGroupValidationError
from src.modules.products.exception import ProductValidationError
from src.modules.splice_types.exception import SpliceTypeValidationError
from src.modules.check_permission.exception import PermissionErrorService
from src.modules.configurator_setting.exception import ConfiguratorSettingValidationError
from src.modules.product_specification.exception import (
    ProductSpecificationInvalidBatch,
)
from src.modules.auth.exception import (
    CaptchaVerificationError,
    GoogleAuthForbidden,
    GoogleEmailNotVerified,
    GoogleOAuthNotConfigured,
    GoogleOAuthStateInvalid,
    InvalidCredentials,
    InvalidGoogleToken,
    InvalidJWTToken,
    InvalidResetToken,
    TooManyLoginAttempts,
    UserInactive,
)
from src.modules.handlers_files.exception import FileTooLarge, InvalidImageFormat
from src.modules.refresh_tokens.exception import RefreshTokenNotFound
from src.modules.users.exception import IncorrectPassword, UserAlreadyExists
from src.modules.quote_requests.exception import (
    QuoteRequestValidationError,
    ColorNotAllowedForProduct,
    RopeCannotBeSplicedError,
    SpliceNotAllowedForProductError,
    SplicePriceRuleNotFound,
)


_SENSITIVE_KEYS = ("password", "secret", "token", "cred", "authorization", "cookie", "api_key", "apikey")


def _mask_sensitive_value(val: Any) -> Any:
    if isinstance(val, dict):
        clean = {}
        for k, v in val.items():
            k_lower = str(k).lower()
            if any(s in k_lower for s in _SENSITIVE_KEYS):
                clean[k] = "[FILTERED]"
            else:
                clean[k] = _mask_sensitive_value(v)
        return clean
    elif isinstance(val, list):
        return [_mask_sensitive_value(item) for item in val]
    return val


def _sanitize_validation_error(err: dict) -> dict:
    sanitized = {}
    for k, v in err.items():
        if k == "ctx":
            if isinstance(v, dict):
                clean_ctx = {}
                for ck, cv in v.items():
                    if isinstance(cv, Exception):
                        clean_ctx[ck] = str(cv)
                    elif isinstance(cv, (int, float, bool, type(None))):
                        clean_ctx[ck] = cv
                    else:
                        clean_ctx[ck] = str(cv)
                sanitized[k] = clean_ctx
            else:
                sanitized[k] = str(v)
        elif k == "input":
            loc_parts = [str(p).lower() for p in err.get("loc", ())]
            if any(s in p for p in loc_parts for s in _SENSITIVE_KEYS):
                sanitized[k] = "[FILTERED]"
            elif isinstance(v, (dict, list)):
                sanitized[k] = _mask_sensitive_value(v)
            elif isinstance(v, str) and any("password" in p for p in loc_parts):
                sanitized[k] = "[FILTERED]"
            else:
                sanitized[k] = v
        else:
            sanitized[k] = v
    return sanitized


def register_exception_handlers(app: FastAPI):

    # ==================== 400 Bad Request ====================
    @app.exception_handler(IncorrectPassword)
    async def incorrect_password_handler(request, exc):
        return JSONResponse(status_code=400, content={"detail": str(exc)})

    @app.exception_handler(InvalidImageFormat)
    async def invalid_image_format_handler(request, exc):
        return JSONResponse(status_code=400, content={"detail": str(exc)})

    @app.exception_handler(ValidationError)
    async def validation_error_handler(request, exc):
        return JSONResponse(status_code=400, content={"detail": str(exc)})

    @app.exception_handler(CategoryValidationError)
    async def category_validation_handler(request, exc):
        return JSONResponse(status_code=400, content={"detail": str(exc)})

    @app.exception_handler(ColorValidationError)
    async def color_validation_handler(request, exc):
        return JSONResponse(status_code=400, content={"detail": str(exc)})

    @app.exception_handler(ConfiguratorExtraValidationError)
    async def configurator_extra_validation_handler(request, exc):
        return JSONResponse(status_code=400, content={"detail": str(exc)})

    @app.exception_handler(MaterialValidationError)
    async def material_validation_handler(request, exc):
        return JSONResponse(status_code=400, content={"detail": str(exc)})

    @app.exception_handler(MaterialGroupValidationError)
    async def material_group_validation_handler(request, exc):
        return JSONResponse(status_code=400, content={"detail": str(exc)})

    @app.exception_handler(ProductValidationError)
    async def product_validation_handler(request, exc):
        return JSONResponse(status_code=400, content={"detail": str(exc)})

    @app.exception_handler(SpliceTypeValidationError)
    async def splice_type_validation_handler(request, exc):
        return JSONResponse(status_code=400, content={"detail": str(exc)})

    @app.exception_handler(NoDataForUpdate)
    async def nodata_handler(request, exc):
        return JSONResponse(status_code=400, content={"detail": "Did not transmit data"})

    @app.exception_handler(DeleteError)
    async def delete_error_handler(request, exc):
        return JSONResponse(status_code=400, content={"detail": str(exc)})

    @app.exception_handler(HasDependencies)
    async def has_dependencies_handler(request, exc):
        return JSONResponse(status_code=400, content={"detail": str(exc)})

    @app.exception_handler(QuoteRequestValidationError)
    async def quote_validation_handler(request, exc):
        return JSONResponse(status_code=400, content={"detail": str(exc)})

    @app.exception_handler(ColorNotAllowedForProduct)
    async def color_not_allowed_handler(request, exc):
        return JSONResponse(status_code=400, content={"detail": str(exc)})

    @app.exception_handler(RopeCannotBeSplicedError)
    async def rope_cannot_be_spliced_handler(request, exc):
        return JSONResponse(status_code=400, content={"detail": str(exc)})

    @app.exception_handler(SpliceNotAllowedForProductError)
    async def splice_not_allowed_handler(request, exc):
        return JSONResponse(status_code=400, content={"detail": str(exc)})

    @app.exception_handler(SplicePriceRuleNotFound)
    async def splice_price_not_found_handler(request, exc):
        return JSONResponse(status_code=400, content={"detail": str(exc)})

    @app.exception_handler(ConfiguratorSettingValidationError)
    async def configurator_setting_validation_handler(request, exc):
        return JSONResponse(status_code=400, content={"detail": str(exc)})

    @app.exception_handler(ProductSpecificationInvalidBatch)
    async def product_specification_invalid_batch_handler(request, exc):
        return JSONResponse(status_code=400, content={"detail": str(exc)})

    # ==================== 401 Unauthorized ====================
    @app.exception_handler(InvalidCredentials)
    async def invalid_credentials_handler(request, exc):
        return JSONResponse(status_code=401, content={"detail": "Invalid credentials"})

    @app.exception_handler(InvalidJWTToken)
    async def invalid_jwt_token_handler(request, exc):
        return JSONResponse(status_code=401, content={"detail": "Invalid or expired token"})

    @app.exception_handler(InvalidGoogleToken)
    async def invalid_google_token_handler(request, exc):
        return JSONResponse(status_code=401, content={"detail": "Invalid or expired Google token"})

    @app.exception_handler(RefreshTokenNotFound)
    async def refresh_token_not_found_handler(request, exc):
        return JSONResponse(status_code=401, content={"detail": "Invalid or expired refresh token"})

    # ==================== 403 Forbidden ====================
    @app.exception_handler(PermissionErrorService)
    async def permission_error_handler(request, exc):
        return JSONResponse(status_code=403, content={"detail": "Forbidden"})

    @app.exception_handler(UserInactive)
    async def user_inactive_handler(request, exc):
        return JSONResponse(status_code=403, content={"detail": "User account is inactive"})

    @app.exception_handler(GoogleEmailNotVerified)
    async def google_email_not_verified_handler(request, exc):
        return JSONResponse(status_code=403, content={"detail": "Google email is not verified"})

    @app.exception_handler(GoogleAuthForbidden)
    async def google_auth_forbidden_handler(request, exc):
        return JSONResponse(status_code=403, content={"detail": "Google sign-in is not allowed for this account"})

    @app.exception_handler(InvalidResetToken)
    async def invalid_reset_token_handler(request, exc):
        return JSONResponse(status_code=400, content={"detail": "Invalid or expired password reset token"})

    @app.exception_handler(GoogleOAuthStateInvalid)
    async def google_oauth_state_invalid_handler(request, exc):
        return JSONResponse(status_code=400, content={"detail": "Invalid or expired Google OAuth state"})

    @app.exception_handler(CaptchaVerificationError)
    async def captcha_verification_error_handler(request, exc):
        return JSONResponse(status_code=400, content={"detail": "Captcha verification failed"})

    @app.exception_handler(GoogleOAuthNotConfigured)
    async def google_oauth_not_configured_handler(request, exc):
        return JSONResponse(status_code=503, content={"detail": "Google OAuth is not properly configured"})

    @app.exception_handler(TooManyLoginAttempts)
    async def too_many_login_attempts_handler(request, exc: TooManyLoginAttempts):
        return JSONResponse(
            status_code=429,
            content={"detail": str(exc)},
            headers={"Retry-After": str(exc.retry_after)},
        )

    # ==================== 404 Not Found ====================
    @app.exception_handler(NotFoundData)
    async def notfound_handler(request, exc):
        return JSONResponse(status_code=404, content={"detail": str(exc)})

    # ==================== 409 Conflict ====================
    @app.exception_handler(UserAlreadyExists)
    async def user_already_exists_handler(request, exc):
        return JSONResponse(status_code=409, content={"detail": "conflict user already exists"})

    @app.exception_handler(IntegrityError)
    async def integrity_error_handler(request, exc):
        return JSONResponse(status_code=409, content={"detail": "conflict with the current state of the resource"})

    @app.exception_handler(DataAlreadyExists)
    async def data_already_exists_handler(request, exc):
        return JSONResponse(status_code=409, content={"detail": str(exc)})

    # ==================== 429 RateLimit ====================
    @app.exception_handler(RateLimitExceeded)
    async def rate_limit_handler(request, exc: RateLimitExceeded):
        detail_str = str(exc.detail).lower() if exc.detail else ""
        if "hour" in detail_str:
            retry_seconds = "3600"
        elif "minute" in detail_str:
            retry_seconds = "60"
        elif "second" in detail_str:
            retry_seconds = "1"
        elif "day" in detail_str:
            retry_seconds = "86400"
        else:
            retry_seconds = "60"

        return JSONResponse(
            status_code=429,
            content={
                "detail": f"Rate limit exceeded: {exc.detail}. Please try again later."
            },
            headers={"Retry-After": retry_seconds}
        )

    # ==================== 422 Unprocessable Entity ====================
    @app.exception_handler(RequestValidationError)
    async def validation_exception_handler(request, exc: RequestValidationError):
        errors = exc.errors()
        if errors:
            first_err = errors[0]
            loc = first_err.get("loc")
            field = loc[-1] if loc else "body"
            readable_msg = f"{field}: {first_err.get('msg', 'Validation error')}"
        else:
            readable_msg = "Validation error"

        sanitized_errors = [_sanitize_validation_error(e) for e in errors]
        return JSONResponse(
            status_code=422,
            content={
                "detail": readable_msg,
                "message": readable_msg,
                "errors": jsonable_encoder(sanitized_errors),
            },
        )

    # ==================== 413 Payload Too Large ====================
    @app.exception_handler(FileTooLarge)
    async def file_too_large_handler(request, exc):
        return JSONResponse(status_code=413, content={"detail": str(exc)})

    # ==================== 500 Internal Server Error ====================
    @app.exception_handler(ServiceException)
    async def service_handler(request, exc):
        return JSONResponse(status_code=500, content={"detail": "Server Error"})

    @app.exception_handler(Exception)
    async def unhandled_exception_handler(request, exc):
        logger.error("Unhandled server exception: %s", exc, exc_info=True)
        return JSONResponse(status_code=500, content={"detail": "Internal server error"})
