from decimal import Decimal

import pytest

from src.modules.shipping.constants import EU_COUNTRY_CODES
from src.modules.shipping.models_dto import (
    ShippingCalculateResponseDTO,
    ShippingRateResponseDTO,
    ShippingTariffsPublicResponseDTO,
    ShippingZoneResponseDTO,
)
from src.modules.users.models import UserRole
from src.tools.init_shipping import init_shipping


@pytest.mark.asyncio
async def test_init_shipping_seeds_idempotently_and_calculates_tariffs(
    session_db,
    client_for_tests,
):
    await init_shipping(session=session_db)
    # Повторный запуск не должен дублировать записи
    await init_shipping(session=session_db)

    tariffs_res = await client_for_tests.get("/shipping/tariffs")
    assert tariffs_res.status_code == 200
    tariffs = ShippingTariffsPublicResponseDTO.model_validate(tariffs_res.json())
    assert tariffs.packaging_weight_g == 300
    assert [z.code for z in tariffs.zones] == ["DE", "CZ", "EU"]

    eu_zone = next(z for z in tariffs.zones if z.code == "EU")
    assert eu_zone.is_default is True
    assert eu_zone.free_shipping_threshold_eur == Decimal("450.00")
    assert len(eu_zone.countries) == 25
    assert "DE" not in eu_zone.countries
    assert "CZ" not in eu_zone.countries
    assert set(eu_zone.countries) | {"DE", "CZ"} == EU_COUNTRY_CODES

    # 1. DE до 2 кг (1500 + 300 = 1800 г) -> 6.19 €
    de_small = await client_for_tests.post(
        "/shipping/calculate",
        json={"country_code": "de", "weight_g": 1500, "subtotal_eur": "99.00"},
    )
    assert de_small.status_code == 200
    de_dto = ShippingCalculateResponseDTO.model_validate(de_small.json())
    assert de_dto.zone_code == "DE"
    assert de_dto.total_weight_g == 1800
    assert de_dto.parcels_count == 1
    assert de_dto.shipping_eur == Decimal("6.19")
    assert de_dto.free_shipping_applied is False
    assert de_dto.amount_to_free_shipping_eur == Decimal("51.00")

    # 2. DE свыше 31.5 кг (35000 + 300 = 35300 г) -> 2 посылки (23.99 + 7.69 = 31.68 €)
    de_heavy = await client_for_tests.post(
        "/shipping/calculate",
        json={"country_code": "DE", "weight_g": 35000, "subtotal_eur": "149.99"},
    )
    assert de_heavy.status_code == 200
    de_heavy_dto = ShippingCalculateResponseDTO.model_validate(de_heavy.json())
    assert de_heavy_dto.parcels_count == 2
    assert de_heavy_dto.shipping_eur == Decimal("31.68")

    # 3. CZ ровно 150 € -> бесплатно
    cz_free = await client_for_tests.post(
        "/shipping/calculate",
        json={"country_code": "CZ", "weight_g": 4000, "subtotal_eur": "150.00"},
    )
    assert cz_free.status_code == 200
    cz_free_dto = ShippingCalculateResponseDTO.model_validate(cz_free.json())
    assert cz_free_dto.zone_code == "CZ"
    assert cz_free_dto.shipping_eur == Decimal("0.00")
    assert cz_free_dto.free_shipping_applied is True

    # 4. CZ 149.99 € (4000 + 300 = 4300 г) -> 17.49 €
    cz_paid = await client_for_tests.post(
        "/shipping/calculate",
        json={"country_code": "CZ", "weight_g": 4000, "subtotal_eur": "149.99"},
    )
    assert cz_paid.status_code == 200
    cz_paid_dto = ShippingCalculateResponseDTO.model_validate(cz_paid.json())
    assert cz_paid_dto.shipping_eur == Decimal("17.49")
    assert cz_paid_dto.amount_to_free_shipping_eur == Decimal("0.01")

    # 5. FR попадает в default-зону EU (порог 450 €)
    fr_res = await client_for_tests.post(
        "/shipping/calculate",
        json={"country_code": "FR", "weight_g": 1500, "subtotal_eur": "300.00"},
    )
    assert fr_res.status_code == 200
    fr_dto = ShippingCalculateResponseDTO.model_validate(fr_res.json())
    assert fr_dto.zone_code == "EU"
    assert fr_dto.shipping_eur == Decimal("14.49")
    assert fr_dto.amount_to_free_shipping_eur == Decimal("150.00")

    fr_free = await client_for_tests.post(
        "/shipping/calculate",
        json={"country_code": "FR", "weight_g": 1500, "subtotal_eur": "450.00"},
    )
    assert fr_free.status_code == 200
    assert ShippingCalculateResponseDTO.model_validate(fr_free.json()).shipping_eur == Decimal("0.00")

    # 6. Страна вне ЕС отклоняется
    us_res = await client_for_tests.post(
        "/shipping/calculate",
        json={"country_code": "US", "weight_g": 1000, "subtotal_eur": "100.00"},
    )
    assert us_res.status_code == 400


@pytest.mark.asyncio
async def test_admin_shipping_permissions(client_for_tests, create_user_fixture):
    from tests.modules.users.fixtures.models_dto import CreateUserFixtureDTO

    _, user_token = await create_user_fixture(new_user=CreateUserFixtureDTO(role=UserRole.USER))
    unauth = await client_for_tests.get("/shipping/admin/zones")
    assert unauth.status_code == 401

    forbidden = await client_for_tests.get(
        "/shipping/admin/zones",
        headers={"Authorization": f"Bearer {user_token}"},
    )
    assert forbidden.status_code == 403


@pytest.mark.asyncio
async def test_admin_crud_zones_copy_rates_bulk_and_dependencies(
    client_for_tests,
    create_user_fixture,
    seed_default_shipping_fixture,
):
    from tests.modules.users.fixtures.models_dto import CreateUserFixtureDTO

    await seed_default_shipping_fixture()
    _, admin_token = await create_user_fixture(new_user=CreateUserFixtureDTO(role=UserRole.ADMIN))
    headers = {"Authorization": f"Bearer {admin_token}"}

    zones_res = await client_for_tests.get("/shipping/admin/zones", headers=headers)
    assert zones_res.status_code == 200
    zones = [ShippingZoneResponseDTO.model_validate(z) for z in zones_res.json()]
    eu_zone = next(z for z in zones if z.code == "EU")

    # Создаём новую зону AT_PL с копированием тарифов из EU
    create_res = await client_for_tests.post(
        "/shipping/admin/zones",
        headers=headers,
        json={
            "code": "at_pl",
            "name": "Австрия и Польша",
            "free_shipping_threshold_eur": "250.00",
            "countries": ["at", "pl"],
            "copy_rates_from_zone_id": eu_zone.id,
        },
    )
    assert create_res.status_code == 201
    new_zone = ShippingZoneResponseDTO.model_validate(create_res.json())
    assert new_zone.code == "AT_PL"
    assert new_zone.countries == ["AT", "PL"]
    assert len(new_zone.rates) == 5

    # После выделения AT и PL в default-зоне EU остаётся 23 страны
    tariffs = ShippingTariffsPublicResponseDTO.model_validate(
        (await client_for_tests.get("/shipping/tariffs")).json()
    )
    eu_public = next(z for z in tariffs.zones if z.code == "EU")
    assert len(eu_public.countries) == 23
    assert "AT" not in eu_public.countries

    # Обновляем тарифы массово (bulk)
    bulk_res = await client_for_tests.put(
        f"/shipping/admin/zones/{new_zone.id}/rates",
        headers=headers,
        json={
            "rates": [
                {"max_weight_g": 2000, "price_eur": "9.90", "is_active": True},
                {"max_weight_g": 10000, "price_eur": "15.90", "is_active": True},
            ]
        },
    )
    assert bulk_res.status_code == 200
    bulk_zone = ShippingZoneResponseDTO.model_validate(bulk_res.json())
    assert [(r.max_weight_g, r.price_eur) for r in bulk_zone.rates] == [
        (2000, Decimal("9.90")),
        (10000, Decimal("15.90")),
    ]

    # Расчёт для AT использует новую зону и её тариф
    calc_at = ShippingCalculateResponseDTO.model_validate(
        (
            await client_for_tests.post(
                "/shipping/calculate",
                json={"country_code": "AT", "weight_g": 1000, "subtotal_eur": "100.00"},
            )
        ).json()
    )
    assert calc_at.zone_code == "AT_PL"
    assert calc_at.shipping_eur == Decimal("9.90")

    # Нельзя удалить зону, пока к ней привязаны страны или тарифы (правило 5.1)
    del_busy = await client_for_tests.delete(f"/shipping/admin/zones/{new_zone.id}", headers=headers)
    assert del_busy.status_code == 400

    # Нельзя удалить последнюю активную ступень у активной зоны
    first_rate_id = bulk_zone.rates[0].id
    second_rate_id = bulk_zone.rates[1].id
    assert (await client_for_tests.delete(f"/shipping/admin/rates/{first_rate_id}", headers=headers)).status_code == 204
    assert (await client_for_tests.delete(f"/shipping/admin/rates/{second_rate_id}", headers=headers)).status_code == 400

    # Нельзя снять флаг default с единственной зоны по умолчанию или удалить её
    unset_default = await client_for_tests.patch(
        f"/shipping/admin/zones/{eu_zone.id}",
        headers=headers,
        json={"is_default": False},
    )
    assert unset_default.status_code == 400
    assert (await client_for_tests.delete(f"/shipping/admin/zones/{eu_zone.id}", headers=headers)).status_code == 400

    # Очищаем страны и переводим зону в неактивную -> удаляем последний тариф и саму зону
    assert (
        await client_for_tests.put(
            f"/shipping/admin/zones/{new_zone.id}/countries",
            headers=headers,
            json={"countries": []},
        )
    ).status_code == 200
    assert (
        await client_for_tests.patch(
            f"/shipping/admin/zones/{new_zone.id}",
            headers=headers,
            json={"is_active": False},
        )
    ).status_code == 200
    assert (await client_for_tests.delete(f"/shipping/admin/rates/{second_rate_id}", headers=headers)).status_code == 204
    assert (await client_for_tests.delete(f"/shipping/admin/zones/{new_zone.id}", headers=headers)).status_code == 204


@pytest.mark.asyncio
async def test_settings_packaging_weight_and_workshop_address(
    client_for_tests,
    create_user_fixture,
):
    from src.modules.settings.models_dto import SettingsPublicResponseDTO, SettingsResponseDTO
    from tests.modules.users.fixtures.models_dto import CreateUserFixtureDTO

    _, admin_token = await create_user_fixture(new_user=CreateUserFixtureDTO(role=UserRole.ADMIN))
    headers = {"Authorization": f"Bearer {admin_token}"}

    patch_res = await client_for_tests.patch(
        "/settings",
        headers=headers,
        json={
            "packaging_weight_g": 450,
            "workshop_name": "Rope-Pro-Line Atelier",
            "workshop_street": "Musterstraße 12",
            "workshop_postal_code": "20457",
            "workshop_city": "Hamburg",
            "workshop_country": "Deutschland",
            "workshop_hours": "Mo-Fr 09:00-17:00",
        },
    )
    assert patch_res.status_code == 200
    updated = SettingsResponseDTO.model_validate(patch_res.json())
    assert updated.packaging_weight_g == 450
    assert updated.workshop_city == "Hamburg"

    pub_res = await client_for_tests.get("/settings/public")
    assert pub_res.status_code == 200
    pub = SettingsPublicResponseDTO.model_validate(pub_res.json())
    assert pub.packaging_weight_g == 450
    assert pub.workshop_name == "Rope-Pro-Line Atelier"
