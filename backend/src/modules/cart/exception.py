from src.modules.base.exception import NotFoundData, ValidationError


class CartItemNotFound(NotFoundData):
    pass


class CartValidationError(ValidationError):
    pass


class CartLimitExceeded(ValidationError):
    pass
