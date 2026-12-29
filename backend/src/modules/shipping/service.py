from decimal import Decimal, ROUND_HALF_UP
from typing import List, Optional, Sequence, Tuple

from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from src.modules.base.exception import NoDataForUpdate, ServiceException
from src.modules.settings.service import SettingsService
from src.modules.shipping.constants import DEFAULT_PACKAGING_WEIGHT_G, EU_COUNTRY_CODES
from src.modules.shipping.exception import (
    ShippingCountryNotSupported,
    ShippingRateAlreadyExists,
    ShippingRateDeleteError,
    ShippingRateNotFound,
    ShippingValidationError,
    ShippingZoneAlreadyExists,
    ShippingZoneHasDependencies,
    ShippingZoneNotFound,
)
from src.modules.shipping.models import ShippingRate, ShippingZone
from src.modules.shipping.models_dto import (
    ShippingCalculateRequestDTO,
    ShippingCalculateResponseDTO,
    ShippingPublicZoneDTO,
    ShippingRateCreateRequestDTO,
    ShippingRateResponseDTO,
    ShippingRateUpdateRequestDTO,
    ShippingTariffsPublicResponseDTO,
    ShippingZoneCountriesUpdateRequestDTO,
    ShippingZoneCreateRequestDTO,
    ShippingZoneRatesBulkRequestDTO,
    ShippingZoneResponseDTO,
    ShippingZoneUpdateRequestDTO,
)
from src.modules.shipping.repository import (
    ShippingRateRepository,
    ShippingZoneCountryRepository,
    ShippingZoneRepository,
)

_CENT = Decimal("0.01")


def _quantize_eur(value: Decimal) -> Decimal:
    return value.quantize(_CENT, rounding=ROUND_HALF_UP)


def calculate_parcels_shipping_cost(
    total_weight_g: int,
    active_rates: Sequence[ShippingRate],
) -> Tuple[Decimal, int]:
    """
    Чистый расчёт стоимости доставки по активным весовым ступеням зоны.
    Если суммарный вес превышает максимальную ступень зоны, посылка автоматически
    делится на несколько отправлений (полные макс. ступени + остаток по таблице).
    """
    if total_weight_g <= 0:
        return Decimal("0.00"), 0

    sorted_rates = sorted(active_rates, key=lambda r: r.max_weight_g)
    if not sorted_rates:
        raise ShippingValidationError("Shipping zone has no active weight rates")

    max_rate = sorted_rates[-1]
    remaining = total_weight_g
    total_cost = Decimal("0.00")
    parcels = 0

    while remaining > max_rate.max_weight_g:
        total_cost += Decimal(str(max_rate.price_eur))
        parcels += 1
        remaining -= max_rate.max_weight_g

    matched = next((r for r in sorted_rates if r.max_weight_g >= remaining), max_rate)
    total_cost += Decimal(str(matched.price_eur))
    parcels += 1

    return _quantize_eur(total_cost), parcels


class ShippingService:

    def __init__(
        self,
        zone_repo: ShippingZoneRepository,
        country_repo: ShippingZoneCountryRepository,
        rate_repo: ShippingRateRepository,
        session_db: AsyncSession,
        settings_service: Optional[SettingsService] = None,
    ):
        self.zone_repo = zone_repo
        self.country_repo = country_repo
        self.rate_repo = rate_repo
        self.session_db = session_db
        self.settings_service = settings_service

    @staticmethod
    def _validate_eu_countries(codes: Sequence[str]) -> List[str]:
        unique_sorted = sorted({c.strip().upper() for c in codes if c and c.strip()})
        invalid = [c for c in unique_sorted if c not in EU_COUNTRY_CODES]
        if invalid:
            raise ShippingCountryNotSupported(
                f"Unsupported shipping country code(s): {', '.join(invalid)}"
            )
        return unique_sorted

    @staticmethod
    def _to_zone_response(zone: ShippingZone) -> ShippingZoneResponseDTO:
        countries = sorted(c.country_code for c in (zone.countries or []))
        rates = [
            ShippingRateResponseDTO.model_validate(r)
            for r in sorted(zone.rates or [], key=lambda x: x.max_weight_g)
        ]
        return ShippingZoneResponseDTO(
            id=zone.id,
            code=zone.code,
            name=zone.name,
            free_shipping_threshold_eur=zone.free_shipping_threshold_eur,
            is_default=zone.is_default,
            is_active=zone.is_active,
            index=zone.index,
            countries=countries,
            rates=rates,
            created_at=zone.created_at,
            updated_at=zone.updated_at,
        )

    async def _get_packaging_weight_g(self) -> int:
        if self.settings_service is None:
            return DEFAULT_PACKAGING_WEIGHT_G
        settings = await self.settings_service.get_settings()
        return int(getattr(settings, "packaging_weight_g", DEFAULT_PACKAGING_WEIGHT_G))

    async def _resolve_zone_for_country(self, country_code: str) -> ShippingZone:
        normalized = country_code.strip().upper()
        if normalized not in EU_COUNTRY_CODES:
            raise ShippingCountryNotSupported(f"Shipping to country '{normalized}' is not supported")

        zone = await self.zone_repo.get_zone_by_country(normalized, active_only=True)
        if zone is not None:
            return zone

        default_zone = await self.zone_repo.get_default_zone(active_only=True)
        if default_zone is not None:
            return default_zone

        raise ShippingZoneNotFound(f"No active shipping zone configured for country '{normalized}'")

    # ==================== Публичные методы ====================

    async def get_public_tariffs(self) -> ShippingTariffsPublicResponseDTO:
        zones = await self.zone_repo.get_all(active_only=True)
        packaging_weight_g = await self._get_packaging_weight_g()

        explicitly_assigned: set[str] = set()
        for zone in zones:
            if not zone.is_default:
                for c in zone.countries or []:
                    explicitly_assigned.add(c.country_code)

        public_zones: List[ShippingPublicZoneDTO] = []
        for zone in zones:
            active_rates = [
                ShippingRateResponseDTO.model_validate(r)
                for r in sorted(zone.rates or [], key=lambda x: x.max_weight_g)
                if r.is_active
            ]
            if zone.is_default:
                zone_countries = sorted(EU_COUNTRY_CODES - explicitly_assigned)
            else:
                zone_countries = sorted(c.country_code for c in (zone.countries or []))

            public_zones.append(
                ShippingPublicZoneDTO(
                    code=zone.code,
                    name=zone.name,
                    free_shipping_threshold_eur=zone.free_shipping_threshold_eur,
                    is_default=zone.is_default,
                    countries=zone_countries,
                    rates=active_rates,
                )
            )

        return ShippingTariffsPublicResponseDTO(
            packaging_weight_g=packaging_weight_g,
            zones=public_zones,
        )

    async def calculate_shipping(
        self,
        data: ShippingCalculateRequestDTO,
    ) -> ShippingCalculateResponseDTO:
        zone = await self._resolve_zone_for_country(data.country_code)
        packaging_weight_g = await self._get_packaging_weight_g()
        has_parcel = data.weight_g > 0 or data.force_parcel
        total_weight_g = (data.weight_g + packaging_weight_g) if has_parcel else 0

        threshold = (
            _quantize_eur(Decimal(str(zone.free_shipping_threshold_eur)))
            if zone.free_shipping_threshold_eur is not None
            else None
        )
        subtotal = _quantize_eur(Decimal(str(data.subtotal_eur)))

        free_applied = threshold is not None and subtotal >= threshold
        if free_applied:
            shipping_eur = Decimal("0.00")
            parcels_count = 1 if has_parcel else 0
            amount_to_free: Optional[Decimal] = Decimal("0.00")
        else:
            active_rates = [r for r in (zone.rates or []) if r.is_active]
            shipping_eur, parcels_count = calculate_parcels_shipping_cost(
                total_weight_g=total_weight_g,
                active_rates=active_rates,
            )
            amount_to_free = (
                _quantize_eur(max(Decimal("0.00"), threshold - subtotal))
                if threshold is not None
                else None
            )

        return ShippingCalculateResponseDTO(
            country_code=data.country_code,
            zone_code=zone.code,
            zone_name=zone.name,
            items_weight_g=data.weight_g,
            packaging_weight_g=packaging_weight_g if has_parcel else 0,
            total_weight_g=total_weight_g,
            parcels_count=parcels_count,
            shipping_eur=shipping_eur,
            free_shipping_applied=free_applied,
            free_shipping_threshold_eur=threshold,
            amount_to_free_shipping_eur=amount_to_free,
        )

    # ==================== Админские методы: зоны ====================

    async def list_zones(self) -> List[ShippingZoneResponseDTO]:
        zones = await self.zone_repo.get_all(active_only=False)
        return [self._to_zone_response(z) for z in zones]

    async def get_zone(self, zone_id: int) -> ShippingZoneResponseDTO:
        zone = await self.zone_repo.get_by_id_with_relations(zone_id)
        if zone is None:
            raise ShippingZoneNotFound(f"Shipping zone #{zone_id} not found")
        return self._to_zone_response(zone)

    async def create_zone(self, data: ShippingZoneCreateRequestDTO) -> ShippingZoneResponseDTO:
        if await self.zone_repo.get_by_code(data.code) is not None:
            raise ShippingZoneAlreadyExists(f"Shipping zone '{data.code}' already exists")

        countries = self._validate_eu_countries(data.countries)
        source_rates: List[ShippingRate] = []
        if data.copy_rates_from_zone_id is not None:
            source_zone = await self.zone_repo.get_by_id_with_relations(data.copy_rates_from_zone_id)
            if source_zone is None:
                raise ShippingZoneNotFound(
                    f"Source shipping zone #{data.copy_rates_from_zone_id} not found"
                )
            source_rates = list(source_zone.rates or [])

        try:
            if data.is_default:
                if not data.is_active:
                    raise ShippingValidationError("Default shipping zone must be active")
                await self.zone_repo.unset_default_zones()
                await self.session_db.flush()

            zone = await self.zone_repo.add_zone(
                {
                    "code": data.code,
                    "name": data.name.strip(),
                    "free_shipping_threshold_eur": data.free_shipping_threshold_eur,
                    "is_default": data.is_default,
                    "is_active": data.is_active,
                    "index": data.index,
                }
            )
            await self.session_db.flush()

            if countries:
                await self.country_repo.remove_codes(countries)
                await self.session_db.flush()
                for code in countries:
                    self.country_repo.add_country(zone.id, code)

            for rate in source_rates:
                await self.rate_repo.add_rate(
                    {
                        "zone_id": zone.id,
                        "max_weight_g": rate.max_weight_g,
                        "price_eur": rate.price_eur,
                        "is_active": rate.is_active,
                    }
                )

            await self.session_db.commit()
        except (ShippingZoneAlreadyExists, ShippingZoneNotFound, ShippingValidationError, ShippingCountryNotSupported):
            await self.session_db.rollback()
            raise
        except IntegrityError as e:
            await self.session_db.rollback()
            raise ShippingZoneAlreadyExists(f"Shipping zone '{data.code}' conflicts with existing data") from e
        except Exception as e:
            await self.session_db.rollback()
            raise ServiceException(str(e)) from e

        created = await self.zone_repo.get_by_id_with_relations(zone.id)
        return self._to_zone_response(created)

    async def update_zone(
        self,
        zone_id: int,
        data: ShippingZoneUpdateRequestDTO,
    ) -> ShippingZoneResponseDTO:
        zone = await self.zone_repo.get_by_id_with_relations(zone_id)
        if zone is None:
            raise ShippingZoneNotFound(f"Shipping zone #{zone_id} not found")

        values = data.model_dump(exclude_unset=True)
        if not values:
            raise NoDataForUpdate("Did not transmit data")

        if "code" in values and values["code"] is not None:
            existing = await self.zone_repo.get_by_code(values["code"])
            if existing is not None and existing.id != zone_id:
                raise ShippingZoneAlreadyExists(f"Shipping zone '{values['code']}' already exists")

        if "name" in values and values["name"] is not None:
            values["name"] = values["name"].strip()
            if not values["name"]:
                raise ShippingValidationError("Zone name cannot be empty")

        next_is_default = values.get("is_default", zone.is_default)
        next_is_active = values.get("is_active", zone.is_active)

        if zone.is_default and next_is_default is False:
            raise ShippingValidationError(
                "Cannot unset default flag directly. Assign is_default=True to another active zone instead."
            )
        if next_is_default and not next_is_active:
            raise ShippingValidationError("Default shipping zone must remain active")

        try:
            if values.get("is_default") is True and not zone.is_default:
                await self.zone_repo.unset_default_zones(exclude_zone_id=zone_id)
                await self.session_db.flush()

            await self.zone_repo.update_zone(zone_id, values)
            await self.session_db.commit()
        except (ShippingZoneAlreadyExists, ShippingValidationError, NoDataForUpdate):
            await self.session_db.rollback()
            raise
        except IntegrityError as e:
            await self.session_db.rollback()
            raise ShippingZoneAlreadyExists("Shipping zone update conflicts with existing data") from e
        except Exception as e:
            await self.session_db.rollback()
            raise ServiceException(str(e)) from e

        updated = await self.zone_repo.get_by_id_with_relations(zone_id)
        return self._to_zone_response(updated)

    async def delete_zone(self, zone_id: int) -> None:
        zone = await self.zone_repo.get_by_id_with_relations(zone_id)
        if zone is None:
            raise ShippingZoneNotFound(f"Shipping zone #{zone_id} not found")
        if zone.is_default:
            raise ShippingValidationError("Cannot delete the default shipping zone")
        if await self.zone_repo.has_dependencies(zone_id):
            raise ShippingZoneHasDependencies(
                "Cannot delete shipping zone while it has assigned countries or rates"
            )

        try:
            await self.zone_repo.delete_zone(zone_id)
            await self.session_db.commit()
        except Exception as e:
            await self.session_db.rollback()
            raise ServiceException(str(e)) from e

    async def replace_zone_countries(
        self,
        zone_id: int,
        data: ShippingZoneCountriesUpdateRequestDTO,
    ) -> ShippingZoneResponseDTO:
        zone = await self.zone_repo.get_by_id_with_relations(zone_id)
        if zone is None:
            raise ShippingZoneNotFound(f"Shipping zone #{zone_id} not found")

        countries = self._validate_eu_countries(data.countries)

        try:
            await self.country_repo.delete_by_zone_id(zone_id)
            if countries:
                await self.country_repo.remove_codes(countries)
            await self.session_db.flush()

            for code in countries:
                self.country_repo.add_country(zone_id, code)

            await self.session_db.commit()
        except Exception as e:
            await self.session_db.rollback()
            raise ServiceException(str(e)) from e

        updated = await self.zone_repo.get_by_id_with_relations(zone_id)
        return self._to_zone_response(updated)

    # ==================== Админские методы: весовые ступени ====================

    async def create_rate(
        self,
        zone_id: int,
        data: ShippingRateCreateRequestDTO,
    ) -> ShippingRateResponseDTO:
        zone = await self.zone_repo.get_by_id_with_relations(zone_id)
        if zone is None:
            raise ShippingZoneNotFound(f"Shipping zone #{zone_id} not found")

        existing = await self.rate_repo.get_by_zone_and_weight(zone_id, data.max_weight_g)
        if existing is not None:
            raise ShippingRateAlreadyExists(
                f"Rate for max_weight_g={data.max_weight_g} already exists in zone #{zone_id}"
            )

        try:
            rate = await self.rate_repo.add_rate(
                {
                    "zone_id": zone_id,
                    "max_weight_g": data.max_weight_g,
                    "price_eur": data.price_eur,
                    "is_active": data.is_active,
                }
            )
            await self.session_db.commit()
            await self.session_db.refresh(rate)
        except IntegrityError as e:
            await self.session_db.rollback()
            raise ShippingRateAlreadyExists(
                f"Rate for max_weight_g={data.max_weight_g} already exists in zone #{zone_id}"
            ) from e
        except Exception as e:
            await self.session_db.rollback()
            raise ServiceException(str(e)) from e

        return ShippingRateResponseDTO.model_validate(rate)

    async def bulk_replace_rates(
        self,
        zone_id: int,
        data: ShippingZoneRatesBulkRequestDTO,
    ) -> ShippingZoneResponseDTO:
        zone = await self.zone_repo.get_by_id_with_relations(zone_id)
        if zone is None:
            raise ShippingZoneNotFound(f"Shipping zone #{zone_id} not found")

        seen_weights: set[int] = set()
        for item in data.rates:
            if item.max_weight_g in seen_weights:
                raise ShippingValidationError(
                    f"Duplicate max_weight_g={item.max_weight_g} in request"
                )
            seen_weights.add(item.max_weight_g)

        if zone.is_active and not any(item.is_active for item in data.rates):
            raise ShippingValidationError("An active shipping zone must have at least one active rate")

        existing_by_weight = {r.max_weight_g: r for r in (zone.rates or [])}
        to_delete_ids = [r.id for r in (zone.rates or []) if r.max_weight_g not in seen_weights]

        try:
            if to_delete_ids:
                await self.rate_repo.delete_by_ids(to_delete_ids)
                await self.session_db.flush()

            for item in data.rates:
                existing = existing_by_weight.get(item.max_weight_g)
                if existing is not None:
                    await self.rate_repo.update_rate(
                        existing.id,
                        {
                            "price_eur": item.price_eur,
                            "is_active": item.is_active,
                        },
                    )
                else:
                    await self.rate_repo.add_rate(
                        {
                            "zone_id": zone_id,
                            "max_weight_g": item.max_weight_g,
                            "price_eur": item.price_eur,
                            "is_active": item.is_active,
                        }
                    )

            await self.session_db.commit()
        except Exception as e:
            await self.session_db.rollback()
            raise ServiceException(str(e)) from e

        updated = await self.zone_repo.get_by_id_with_relations(zone_id)
        return self._to_zone_response(updated)

    async def update_rate(
        self,
        rate_id: int,
        data: ShippingRateUpdateRequestDTO,
    ) -> ShippingRateResponseDTO:
        rate = await self.rate_repo.get_rate_by_id(rate_id)
        if rate is None:
            raise ShippingRateNotFound(f"Shipping rate #{rate_id} not found")

        values = data.model_dump(exclude_unset=True)
        if not values:
            raise NoDataForUpdate("Did not transmit data")

        if "max_weight_g" in values and values["max_weight_g"] is not None:
            conflict = await self.rate_repo.get_by_zone_and_weight(
                zone_id=rate.zone_id,
                max_weight_g=values["max_weight_g"],
                exclude_rate_id=rate_id,
            )
            if conflict is not None:
                raise ShippingRateAlreadyExists(
                    f"Rate for max_weight_g={values['max_weight_g']} already exists in zone #{rate.zone_id}"
                )

        if values.get("is_active") is False and rate.is_active:
            zone = await self.zone_repo.get_by_id_with_relations(rate.zone_id)
            if zone and zone.is_active:
                other_active = [r for r in (zone.rates or []) if r.is_active and r.id != rate_id]
                if not other_active:
                    raise ShippingValidationError(
                        "Cannot deactivate the last active rate of an active shipping zone"
                    )

        try:
            updated = await self.rate_repo.update_rate(rate_id, values)
            await self.session_db.commit()
            await self.session_db.refresh(updated)
        except IntegrityError as e:
            await self.session_db.rollback()
            raise ShippingRateAlreadyExists("Shipping rate update conflicts with existing data") from e
        except Exception as e:
            await self.session_db.rollback()
            raise ServiceException(str(e)) from e

        return ShippingRateResponseDTO.model_validate(updated)

    async def delete_rate(self, rate_id: int) -> None:
        rate = await self.rate_repo.get_rate_by_id(rate_id)
        if rate is None:
            raise ShippingRateNotFound(f"Shipping rate #{rate_id} not found")

        zone = await self.zone_repo.get_by_id_with_relations(rate.zone_id)
        if zone and zone.is_active and rate.is_active:
            other_active = [r for r in (zone.rates or []) if r.is_active and r.id != rate_id]
            if not other_active:
                raise ShippingRateDeleteError(
                    "Cannot delete the last active rate of an active shipping zone"
                )

        try:
            await self.rate_repo.delete_rate(rate_id)
            await self.session_db.commit()
        except Exception as e:
            await self.session_db.rollback()
            raise ServiceException(str(e)) from e
