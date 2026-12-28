from decimal import Decimal
from typing import Tuple

# Все 27 стран — участниц ЕС (ISO 3166-1 alpha-2)
EU_COUNTRY_CODES: frozenset[str] = frozenset({
    "DE",
    "CZ",
    "AT",
    "BE",
    "BG",
    "HR",
    "CY",
    "DK",
    "EE",
    "FI",
    "FR",
    "GR",
    "HU",
    "IE",
    "IT",
    "LV",
    "LT",
    "LU",
    "MT",
    "NL",
    "PL",
    "PT",
    "RO",
    "SK",
    "SI",
    "ES",
    "SE",
})

DEFAULT_PACKAGING_WEIGHT_G: int = 300

# Начальные зоны доставки на основе онлайн-тарифов DHL Paket (с трек-номером и страховкой до 500 €)
DEFAULT_SHIPPING_ZONES: Tuple[dict, ...] = (
    {
        "code": "DE",
        "name": "Германия",
        "free_shipping_threshold_eur": Decimal("150.00"),
        "is_default": False,
        "is_active": True,
        "index": 1,
        "countries": ["DE"],
        "rates": [
            (2000, Decimal("6.19")),
            (5000, Decimal("7.69")),
            (10000, Decimal("10.49")),
            (20000, Decimal("18.99")),
            (31500, Decimal("23.99")),
        ],
    },
    {
        "code": "CZ",
        "name": "Чехия",
        "free_shipping_threshold_eur": Decimal("150.00"),
        "is_default": False,
        "is_active": True,
        "index": 2,
        "countries": ["CZ"],
        "rates": [
            (2000, Decimal("14.49")),
            (5000, Decimal("17.49")),
            (10000, Decimal("22.49")),
            (20000, Decimal("28.49")),
            (30000, Decimal("45.49")),
        ],
    },
    {
        "code": "EU",
        "name": "Остальной ЕС",
        "free_shipping_threshold_eur": Decimal("450.00"),
        "is_default": True,
        "is_active": True,
        "index": 3,
        "countries": [],
        "rates": [
            (2000, Decimal("14.49")),
            (5000, Decimal("17.49")),
            (10000, Decimal("22.49")),
            (20000, Decimal("28.49")),
            (30000, Decimal("45.49")),
        ],
    },
)
