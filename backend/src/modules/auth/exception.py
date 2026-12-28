from src.modules.base.exception import ServiceException


class InvalidJWTToken(ServiceException):
    pass


class InvalidCredentials(ServiceException):
    pass


class UserInactive(ServiceException):
    pass


class InvalidGoogleToken(ServiceException):
    pass


class GoogleEmailNotVerified(ServiceException):
    pass


class GoogleAuthForbidden(ServiceException):
    pass


class GoogleOAuthStateInvalid(ServiceException):
    pass


class GoogleOAuthNotConfigured(ServiceException):
    pass


class InvalidResetToken(ServiceException):
    pass


class TooManyLoginAttempts(ServiceException):
    def __init__(self, message: str = "Too many failed login attempts. Please try again later.", retry_after: int = 900):
        super().__init__(message)
        self.retry_after = max(1, int(retry_after))


class CaptchaVerificationError(ServiceException):
    pass
