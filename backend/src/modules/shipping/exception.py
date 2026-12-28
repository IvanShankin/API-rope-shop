from src.modules.base.exception import (
    DataAlreadyExists,
    DeleteError,
    HasDependencies,
    NotFoundData,
    ValidationError,
)


class ShippingZoneNotFound(NotFoundData):
    pass


class ShippingRateNotFound(NotFoundData):
    pass


class ShippingZoneAlreadyExists(DataAlreadyExists):
    pass


class ShippingRateAlreadyExists(DataAlreadyExists):
    pass


class ShippingValidationError(ValidationError):
    pass


class ShippingCountryNotSupported(ValidationError):
    pass


class ShippingZoneHasDependencies(HasDependencies):
    pass


class ShippingRateDeleteError(DeleteError):
    pass
