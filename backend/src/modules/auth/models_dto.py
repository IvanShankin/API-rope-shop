from typing import Any

from pydantic import BaseModel, EmailStr, Field, model_validator

from src.modules.users.models_dto import UserResponse


class RefreshTokenRequest(BaseModel):
    refresh_token: str


class TokenResponse(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str


class AuthResponse(TokenResponse):
    user: UserResponse
    is_new_user: bool = False


class GoogleExchangeRequest(BaseModel):
    code: str = Field(min_length=1, max_length=256)


class GoogleExchangeResponse(AuthResponse):
    next_url: str = "/account/"


class GoogleUserInfo(BaseModel):
    sub: str
    email: EmailStr
    email_verified: bool
    full_name: str | None = None


class ForgotPasswordRequest(BaseModel):
    email: EmailStr
    captcha_token: str | None = None
    lang: str | None = Field(default=None, max_length=10)


class ForgotPasswordResponse(BaseModel):
    detail: str = "If an account with that email exists, a password reset link has been sent."


class ResetPasswordRequest(BaseModel):
    token: str = Field(min_length=1, max_length=512)
    new_password: str = Field(min_length=8)
    confirm_password: str | None = None

    @model_validator(mode="before")
    @classmethod
    def populate_aliases(cls, data: Any) -> Any:
        if isinstance(data, dict):
            if "confirm_password" not in data and "new_password_confirm" in data:
                data["confirm_password"] = data["new_password_confirm"]
        return data

    @model_validator(mode="after")
    def validate_password_match(self):
        if self.confirm_password is not None and self.confirm_password != self.new_password:
            raise ValueError("New password and confirmation do not match")
        return self


class ResetPasswordResponse(BaseModel):
    detail: str = "Password has been reset successfully."


class LogoutRequest(BaseModel):
    refresh_token: str


class LogoutResponse(BaseModel):
    success: bool
