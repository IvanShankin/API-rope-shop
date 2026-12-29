from src.modules.base.exception import (
    DataAlreadyExists,
    NotFoundData,
    ValidationError,
)


class OrderNotFound(NotFoundData):
    """Заказ не найден или не принадлежит текущему пользователю."""


class OrderValidationError(ValidationError):
    """Ошибка валидации при оформлении или изменении заказа."""


class OrderPaidModificationForbidden(DataAlreadyExists):
    """Запрещено изменять финансовые поля уже оплаченного заказа (409 Conflict)."""


class OrderPaymentConflict(DataAlreadyExists):
    """Конфликт при обновлении статуса оплаты заказа (409 Conflict)."""
