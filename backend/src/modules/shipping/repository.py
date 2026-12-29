from typing import Any, List, Optional, Sequence

from sqlalchemy import delete, exists, or_, select, update
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from src.modules.base.repository_model import BaseRepository
from src.modules.shipping.models import (
    ShippingRate,
    ShippingZone,
    ShippingZoneCountry,
)
from src.modules.shipping.models_dto import (
    ShippingRateInsertDTO,
    ShippingZoneInsertDTO,
)


class ShippingZoneRepository(BaseRepository):

    def __init__(self, session: AsyncSession):
        super().__init__(session=session, model=ShippingZone)

    def _with_relations(self):
        return (
            selectinload(ShippingZone.countries),
            selectinload(ShippingZone.rates),
        )

    async def get_all(self, active_only: bool = False) -> List[ShippingZone]:
        stmt = (
            select(ShippingZone)
            .options(*self._with_relations())
            .order_by(ShippingZone.index.asc(), ShippingZone.id.asc())
        )
        if active_only:
            stmt = stmt.where(ShippingZone.is_active.is_(True))
        result = await self.session.execute(stmt)
        return list(result.scalars().unique().all())

    async def get_by_id_with_relations(self, zone_id: int) -> Optional[ShippingZone]:
        stmt = (
            select(ShippingZone)
            .options(*self._with_relations())
            .where(ShippingZone.id == zone_id)
            .execution_options(populate_existing=True)
        )
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def get_by_code(self, code: str) -> Optional[ShippingZone]:
        stmt = select(ShippingZone).where(ShippingZone.code == code)
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def get_default_zone(self, active_only: bool = True) -> Optional[ShippingZone]:
        stmt = (
            select(ShippingZone)
            .options(*self._with_relations())
            .where(ShippingZone.is_default.is_(True))
        )
        if active_only:
            stmt = stmt.where(ShippingZone.is_active.is_(True))
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def get_zone_by_country(self, country_code: str, active_only: bool = True) -> Optional[ShippingZone]:
        stmt = (
            select(ShippingZone)
            .join(ShippingZoneCountry, ShippingZoneCountry.zone_id == ShippingZone.id)
            .options(*self._with_relations())
            .where(ShippingZoneCountry.country_code == country_code)
        )
        if active_only:
            stmt = stmt.where(ShippingZone.is_active.is_(True))
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def unset_default_zones(self, exclude_zone_id: Optional[int] = None) -> None:
        stmt = update(ShippingZone).where(ShippingZone.is_default.is_(True))
        if exclude_zone_id is not None:
            stmt = stmt.where(ShippingZone.id != exclude_zone_id)
        await self.session.execute(stmt.values(is_default=False))

    async def add_zone(self, data: ShippingZoneInsertDTO) -> ShippingZone:
        return self.add(data.model_dump())

    async def update_zone(self, zone_id: int, values: dict[str, Any]) -> Optional[ShippingZone]:
        stmt = (
            update(ShippingZone)
            .where(ShippingZone.id == zone_id)
            .values(**values)
            .returning(ShippingZone)
            .execution_options(synchronize_session="fetch")
        )
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def delete_zone(self, zone_id: int) -> None:
        await self.session.execute(delete(ShippingZone).where(ShippingZone.id == zone_id))

    async def has_dependencies(self, zone_id: int) -> bool:
        """Проверяет наличие привязанных стран или тарифов у зоны."""
        stmt = select(
            or_(
                exists().where(ShippingZoneCountry.zone_id == zone_id),
                exists().where(ShippingRate.zone_id == zone_id),
            )
        )
        result = await self.session.execute(stmt)
        return bool(result.scalar())


class ShippingZoneCountryRepository(BaseRepository):

    def __init__(self, session: AsyncSession):
        super().__init__(session=session, model=ShippingZoneCountry)

    async def get_by_zone_id(self, zone_id: int) -> List[ShippingZoneCountry]:
        stmt = (
            select(ShippingZoneCountry)
            .where(ShippingZoneCountry.zone_id == zone_id)
            .order_by(ShippingZoneCountry.country_code.asc())
        )
        result = await self.session.execute(stmt)
        return list(result.scalars().all())

    async def get_by_codes(self, codes: Sequence[str]) -> List[ShippingZoneCountry]:
        if not codes:
            return []
        stmt = select(ShippingZoneCountry).where(ShippingZoneCountry.country_code.in_(codes))
        result = await self.session.execute(stmt)
        return list(result.scalars().all())

    async def remove_codes(self, codes: Sequence[str]) -> None:
        if not codes:
            return
        await self.session.execute(
            delete(ShippingZoneCountry).where(ShippingZoneCountry.country_code.in_(codes))
        )

    async def delete_by_zone_id(self, zone_id: int) -> None:
        await self.session.execute(
            delete(ShippingZoneCountry).where(ShippingZoneCountry.zone_id == zone_id)
        )

    def add_country(self, zone_id: int, country_code: str) -> ShippingZoneCountry:
        return self.add({"zone_id": zone_id, "country_code": country_code})


class ShippingRateRepository(BaseRepository):

    def __init__(self, session: AsyncSession):
        super().__init__(session=session, model=ShippingRate)

    async def get_rate_by_id(self, rate_id: int) -> Optional[ShippingRate]:
        return await self.get_by_id(ShippingRate, rate_id)

    async def get_by_zone_id(self, zone_id: int, active_only: bool = False) -> List[ShippingRate]:
        stmt = (
            select(ShippingRate)
            .where(ShippingRate.zone_id == zone_id)
            .order_by(ShippingRate.max_weight_g.asc())
        )
        if active_only:
            stmt = stmt.where(ShippingRate.is_active.is_(True))
        result = await self.session.execute(stmt)
        return list(result.scalars().all())

    async def get_by_zone_and_weight(
        self,
        zone_id: int,
        max_weight_g: int,
        exclude_rate_id: Optional[int] = None,
    ) -> Optional[ShippingRate]:
        stmt = select(ShippingRate).where(
            ShippingRate.zone_id == zone_id,
            ShippingRate.max_weight_g == max_weight_g,
        )
        if exclude_rate_id is not None:
            stmt = stmt.where(ShippingRate.id != exclude_rate_id)
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def add_rate(self, data: ShippingRateInsertDTO) -> ShippingRate:
        return self.add(data.model_dump())

    async def update_rate(self, rate_id: int, values: dict[str, Any]) -> Optional[ShippingRate]:
        stmt = (
            update(ShippingRate)
            .where(ShippingRate.id == rate_id)
            .values(**values)
            .returning(ShippingRate)
            .execution_options(synchronize_session="fetch")
        )
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def delete_rate(self, rate_id: int) -> None:
        await self.session.execute(delete(ShippingRate).where(ShippingRate.id == rate_id))

    async def delete_by_ids(self, rate_ids: Sequence[int]) -> None:
        if not rate_ids:
            return
        await self.session.execute(delete(ShippingRate).where(ShippingRate.id.in_(rate_ids)))
