from datetime import datetime, UTC
from decimal import Decimal

import pytest
import pytest_asyncio
from sqlalchemy import select

from src.modules.base.database_model import Language
from src.modules.cart.models import Cart
from src.modules.cart.models_dto import CartResponseDTO
from src.modules.cart.repository import CartItemRepository, CartRepository
from src.modules.configurator_extra.models import BillingType
from src.modules.configurator_setting.models import Currency
from src.modules.orders.exception import OrderPaymentConflict
from src.modules.orders.models import OrderPaymentStatus, OrderStatus
from src.modules.orders.models_dto import OrderListResponseDTO, OrderResponseDTO
from src.modules.orders.repository import OrderRepository
from src.modules.orders.service import OrderService
from src.modules.products.models import PriceUnit, ProductType
from src.modules.settings.repository import SettingsRepository
from src.modules.settings.service import SettingsService
from src.modules.splice_types.models import SpliceCategory, SpliceVisualType
from src.modules.users.models import AccountType, UserRole
from tests.modules.colors.fixtures.models_dto import CreateColorFixtureDTO
from tests.modules.configurator_extra.fixtures.models_dto import (
    CreateConfiguratorExtraFixtureDTO,
)
from tests.modules.configurator_setting.fixtures.models_dto import (
    CreateConfiguratorSettingFixtureDTO,
)
from tests.modules.material_groups.fixtures.models_dto import (
    CreateMaterialGroupFixtureDTO,
)
from tests.modules.products.fixtures.models_dto import CreateProductFixtureDTO
from tests.modules.rope_allowed_splice.fixtures.models_dto import (
    CreateRopeAllowedSpliceFixtureDTO,
)
from tests.modules.rope_product_color.fixtures.models_dto import (
    CreateRopeProductColorFixtureDTO,
)
from tests.modules.rope_products.fixtures.models_dto import (
    CreateRopeProductFixtureDTO,
    CreateRopeVariantFixtureDTO,
)
from tests.modules.settings.fixtures.models_dto import CreateSettingsFixtureDTO
from tests.modules.splice_materials.fixtures.models_dto import (
    CreateSpliceMaterialFixtureDTO,
)
from tests.modules.splice_prices.fixtures.models_dto import (
    CreateSplicePriceRuleFixtureDTO,
)
from tests.modules.splice_types.fixtures.models_dto import CreateSpliceTypeFixtureDTO
from tests.modules.users.fixtures.models_dto import CreateUserFixtureDTO


@pytest_asyncio.fixture
async def orders_seed(
    seed_default_shipping_fixture,
    create_settings_fixture,
    create_configurator_setting_fixture,
    create_color_fixture,
    create_material_group_fixture,
    create_splice_material_fixture,
    create_splice_type_fixture,
    create_splice_price_rule_fixture,
    create_product_fixture,
    create_rope_product_fixture,
    create_rope_variant_fixture,
    create_rope_product_color_fixture,
    create_rope_allowed_splice_fixture,
    create_configurator_extra_fixture,
):
    await seed_default_shipping_fixture()

    await create_settings_fixture(
        CreateSettingsFixtureDTO(
            telegram_notifications_enabled=False,
            email_notifications_enabled=False,
            company_name="Rope Pro Line",
            packaging_weight_g=300,
            workshop_name="Rope Pro Line Werkstatt",
            workshop_street="Seilergasse 12",
            workshop_postal_code="10115",
            workshop_city="Berlin",
            workshop_country="DE",
            workshop_hours="Mo-Fr 09:00-17:00",
        )
    )
    await create_configurator_setting_fixture(
        CreateConfiguratorSettingFixtureDTO(
            min_length_m=1.0,
            max_length_m=200.0,
            splice_allowance_until_mm=12.0,
            splice_allowance_until_m=0.6,
            splice_allowance_over_m=1.0,
            urgent_surcharge_per_splice=10.0,
            urgent_max_splices=6,
            currency=Currency.EUR,
            vat_rate=19.0,
            vat_note="inkl. 19% MwSt.",
        )
    )

    color = await create_color_fixture(
        CreateColorFixtureDTO(
            code="blue",
            hex="#0000FF",
            index=1,
            is_active=True,
            locale=Language.GER,
            name="Blau",
        )
    )
    mat_group = await create_material_group_fixture(
        CreateMaterialGroupFixtureDTO(
            code="hmpe",
            index=1,
            is_active=True,
            locale=Language.GER,
            name="HMPE",
        )
    )
    splice_mat = await create_splice_material_fixture(
        CreateSpliceMaterialFixtureDTO(
            code="dyneema",
            name="Dyneema",
            is_active=True,
        )
    )
    loop_type = await create_splice_type_fixture(
        CreateSpliceTypeFixtureDTO(
            code="eye_splice",
            category=SpliceCategory.LOOP,
            visual_type=SpliceVisualType.AUG_SPLICE,
            index=1,
            is_active=True,
            locale=Language.GER,
            name="Augspleiß",
        )
    )
    await create_splice_price_rule_fixture(
        CreateSplicePriceRuleFixtureDTO(
            splice_type_id=loop_type.id,
            splice_material_id=splice_mat.id,
            diameter_from_mm=4.0,
            diameter_to_mm=20.0,
            price=20.0,
            is_active=True,
        )
    )

    rope = await create_product_fixture(
        CreateProductFixtureDTO(
            slug="dyneema-rope",
            product_type=ProductType.ROPE.value,
            price_unit=PriceUnit.METER.value,
            has_configurator=True,
            is_active=True,
            locale=Language.GER,
            name="Dyneema Tau",
        )
    )
    rope_var = await create_rope_variant_fixture(
        CreateRopeVariantFixtureDTO(
            product_id=rope.id,
            variant_name="10 mm",
            size_value=10.0,
            weight_g=80.0,
            price=5.0,
            is_active=True,
        )
    )
    await create_rope_product_fixture(
        CreateRopeProductFixtureDTO(
            product_id=rope.id,
            material_group_id=mat_group.id,
            splice_material_id=splice_mat.id,
            can_be_spliced=True,
        )
    )
    await create_rope_product_color_fixture(
        CreateRopeProductColorFixtureDTO(
            product_id=rope.id,
            color_id=color.id,
            index=0,
        )
    )
    await create_rope_allowed_splice_fixture(
        CreateRopeAllowedSpliceFixtureDTO(
            product_id=rope.id,
            splice_type_id=loop_type.id,
        )
    )

    shackle = await create_product_fixture(
        CreateProductFixtureDTO(
            slug="soft-shackle",
            product_type=ProductType.HARDWARE.value,
            price_unit=PriceUnit.PIECE.value,
            has_configurator=False,
            is_active=True,
            locale=Language.GER,
            name="Softschäkel",
        )
    )
    shackle_var = await create_rope_variant_fixture(
        CreateRopeVariantFixtureDTO(
            product_id=shackle.id,
            variant_name="M8",
            size_value=8.0,
            weight_g=200.0,
            price=25.0,
            is_active=True,
        )
    )

    extra_fixed = await create_configurator_extra_fixture(
        CreateConfiguratorExtraFixtureDTO(
            code="setup_fee",
            price=10.0,
            billing_type=BillingType.FIXED,
            index=1,
            is_active=True,
            locale=Language.GER,
            name="Setup",
        )
    )

    return {
        "color": color,
        "splice_mat": splice_mat,
        "loop_type": loop_type,
        "rope": rope,
        "rope_var": rope_var,
        "shackle": shackle,
        "shackle_var": shackle_var,
        "extra_fixed": extra_fixed,
    }


@pytest.mark.asyncio
async def test_checkout_auth_and_validations(
    client_for_tests,
    create_user_fixture,
    orders_seed,
):
    assert (await client_for_tests.post("/orders", json={})).status_code == 401
    assert (await client_for_tests.get("/orders/me")).status_code == 401
    assert (await client_for_tests.get("/orders/me/1")).status_code == 401

    _, token = await create_user_fixture(new_user=CreateUserFixtureDTO(role=UserRole.USER))
    _, admin_token = await create_user_fixture(new_user=CreateUserFixtureDTO(role=UserRole.ADMIN))
    hdr = {"Authorization": f"Bearer {token}"}
    admin_hdr = {"Authorization": f"Bearer {admin_token}"}

    # Пустая корзина -> 400
    empty_res = await client_for_tests.post(
        "/orders",
        headers=hdr,
        json={
            "shipping_country_code": "DE",
            "shipping_city": "Berlin",
            "shipping_postal_code": "10115",
            "shipping_street": "Torstr. 1",
        },
    )
    assert empty_res.status_code == 400

    # Добавляем товар
    await client_for_tests.post(
        "/cart/items",
        headers=hdr,
        json={
            "item_type": "catalog",
            "product_id": orders_seed["shackle"].id,
            "variant_id": orders_seed["shackle_var"].id,
            "quantity": 1,
        },
    )

    # Нет адреса -> 400
    no_addr = await client_for_tests.post("/orders", headers=hdr, json={"shipping_country_code": "DE"})
    assert no_addr.status_code == 400

    # Страна вне ЕС -> 400
    us_res = await client_for_tests.post(
        "/orders",
        headers=hdr,
        json={
            "shipping_country_code": "US",
            "shipping_city": "NYC",
            "shipping_postal_code": "10001",
            "shipping_street": "5th Ave",
        },
    )
    assert us_res.status_code == 400

    # Недоступный товар в корзине -> 400, корзина сохраняется
    deactivate_res = await client_for_tests.patch(
        f"/products/{orders_seed['shackle'].id}",
        headers=admin_hdr,
        json={"is_active": False},
    )
    assert deactivate_res.status_code == 200

    unavail_res = await client_for_tests.post(
        "/orders",
        headers=hdr,
        json={
            "shipping_country_code": "DE",
            "shipping_city": "Berlin",
            "shipping_postal_code": "10115",
            "shipping_street": "Torstr. 1",
        },
    )
    assert unavail_res.status_code == 400
    cart_res = await client_for_tests.get("/cart", headers=hdr)
    assert CartResponseDTO.model_validate(cart_res.json()).items_count == 1


@pytest.mark.asyncio
async def test_b2b_mixed_checkout_snapshots_workshop_visibility_and_paid_flow(
    session_db,
    client_for_tests,
    create_user_fixture,
    orders_seed,
    config_fix,
):
    user, token = await create_user_fixture(
        new_user=CreateUserFixtureDTO(
            role=UserRole.USER,
            account_type=AccountType.B2B,
            full_name="Max Mustermann",
            phone="+4930123456",
            default_country_code="DE",
            default_city="Hamburg",
            default_postal_code="20095",
            default_street="Hafenstr. 10",
            preferred_language="ru",
            company_name="Nordic Rigging GmbH",
            vat_id="DE318492051",
            company_phone="+4940111222",
            company_website="https://nordic-rigging.de",
            company_info="Marine rigging",
        )
    )

    _, admin_token = await create_user_fixture(new_user=CreateUserFixtureDTO(role=UserRole.ADMIN))
    user_hdr = {"Authorization": f"Bearer {token}"}
    admin_hdr = {"Authorization": f"Bearer {admin_token}"}

    # Смешанная корзина: catalog + rope_config (с FIXED extra) + service_splice (давальческий канат) + is_urgent
    await client_for_tests.post(
        "/cart/items",
        headers=user_hdr,
        json={
            "item_type": "catalog",
            "product_id": orders_seed["shackle"].id,
            "variant_id": orders_seed["shackle_var"].id,
            "quantity": 1,  # 25.00 €, 200 г
        },
    )
    await client_for_tests.post(
        "/cart/items",
        headers=user_hdr,
        json={
            "item_type": "rope_config",
            "product_id": orders_seed["rope"].id,
            "color_id": orders_seed["color"].id,
            "diameter_mm": 10,
            "length_m": 10,
            "quantity": 1,
            "end_a_type_id": orders_seed["loop_type"].id,
            "extra_ids": [orders_seed["extra_fixed"].id],
            # effective = 10.6 -> rope 53.00 + splice 20.00 + extra 10.00 = 83.00 €, weight = 848 г
        },
    )
    await client_for_tests.post(
        "/cart/items",
        headers=user_hdr,
        json={
            "item_type": "service_splice",
            "splice_type_id": orders_seed["loop_type"].id,
            "splice_material_id": orders_seed["splice_mat"].id,
            "diameter_mm": 10,
            "quantity": 1,  # 20.00 €, 0 г, has_customer_rope=True
            "extra_ids": [orders_seed["extra_fixed"].id],  # deduplicated -> 0.00 €
        },
    )
    await client_for_tests.patch("/cart", headers=user_hdr, json={"is_urgent": True})

    # Автоподстановка адреса и B2B-реквизитов из профиля + locale="ru" -> "rus"
    create_res = await client_for_tests.post(
        "/orders",
        headers=user_hdr,
        json={"comment": "Bitte schnell versenden"},
    )
    assert create_res.status_code == 201
    order = OrderResponseDTO.model_validate(create_res.json())

    year = datetime.now(UTC).year
    assert order.order_number == f"RPL-{year}-0001"
    assert order.status == OrderStatus.NEW
    assert order.payment_status == OrderPaymentStatus.PENDING
    assert order.locale == "rus"
    assert order.customer_account_type == "b2b"
    assert order.company_name == "Nordic Rigging GmbH"
    assert order.vat_id == "DE318492051"
    assert order.shipping_country_code == "DE"
    assert order.shipping_city == "Hamburg"
    assert order.has_customer_rope is True
    assert order.is_shipping_estimated is True
    assert order.can_pay_online is True
    # До оплаты адрес мастерской клиенту скрыт (ТЗ §4)
    assert order.workshop_address_snapshot is None

    # Итоги: subtotal = 25 + 83 + 20 = 128.00; urgent = 2 splices * 10 = 20.00 -> 148.00 < 150.00!
    # Вес = 200 + 848 + 0 = 1048 г + 300 г упаковка = 1348 г -> DE <= 2 кг = 6.19 €
    assert order.subtotal_eur == Decimal("128.00")
    assert order.urgent_surcharge_eur == Decimal("20.00")
    assert order.shipping_eur == Decimal("6.19")
    assert order.total_eur == Decimal("154.19")
    assert order.vat_amount_eur == Decimal("24.62")  # 154.19 - 154.19/1.19 = 24.618 -> 24.62
    assert len(order.items) == 3

    # Корзина очищена и is_urgent сброшен
    cart_after = await session_db.scalar(select(Cart).where(Cart.user_id == user.id))
    assert cart_after is not None and cart_after.is_urgent is False
    cart_dto = CartResponseDTO.model_validate((await client_for_tests.get("/cart", headers=user_hdr)).json())
    assert cart_dto.items_count == 0

    # Изменение цены товара в каталоге не должно менять снапшот заказа
    price_res = await client_for_tests.patch(
        f"/rope_variants/{orders_seed['shackle_var'].id}",
        headers=admin_hdr,
        json={"price": 99.0},
    )
    assert price_res.status_code == 200

    # Админ видит адрес мастерской ещё до оплаты
    admin_get = await client_for_tests.get(f"/orders/admin/{order.id}", headers=admin_hdr)
    assert admin_get.status_code == 200
    admin_order = OrderResponseDTO.model_validate(admin_get.json())
    assert admin_order.workshop_address_snapshot is not None
    assert admin_order.workshop_address_snapshot.city == "Berlin"
    shackle_snap = next(i for i in admin_order.items if i.product_id == orders_seed["shackle"].id)
    assert shackle_snap.total_eur == Decimal("25.00")

    # Идемпотентная фиксация оплаты (хук для будущего модуля payments)
    order_service = OrderService(
        order_repo=OrderRepository(session=session_db),
        cart_repo=CartRepository(session=session_db),
        cart_item_repo=CartItemRepository(session=session_db),
        pricing_service=None,  # type: ignore[arg-type]
        settings_service=SettingsService(SettingsRepository(session_db), session_db, config_fix),
        session_db=session_db,
    )
    paid_dto, newly_paid = await order_service.mark_order_paid(
        order.id,
        provider="stripe",
        transaction_id="cs_test_123",
        session_id="sess_123",
    )
    assert newly_paid is True
    assert paid_dto.payment_status == OrderPaymentStatus.PAID

    # Повторный webhook с тем же transaction_id -> идемпотентно
    _, newly_paid_again = await order_service.mark_order_paid(
        order.id,
        provider="stripe",
        transaction_id="cs_test_123",
    )
    assert newly_paid_again is False

    # Webhook с другим transaction_id -> 409 Conflict
    with pytest.raises(OrderPaymentConflict):
        await order_service.mark_order_paid(
            order.id,
            provider="stripe",
            transaction_id="cs_other_999",
        )

    # После оплаты клиент видит адрес мастерской, а can_pay_online = False
    client_after_paid = await client_for_tests.get(f"/orders/me/{order.id}", headers=user_hdr)
    assert client_after_paid.status_code == 200
    paid_client_dto = OrderResponseDTO.model_validate(client_after_paid.json())
    assert paid_client_dto.workshop_address_snapshot is not None
    assert paid_client_dto.workshop_address_snapshot.street == "Seilergasse 12"
    assert paid_client_dto.can_pay_online is False

    # Защита итоговой суммы оплаченного заказа от редактирования -> 409
    assert (
        await client_for_tests.patch(
            f"/orders/admin/{order.id}",
            headers=admin_hdr,
            json={"shipping_eur": "0.00"},
        )
    ).status_code == 409
    assert (
        await client_for_tests.patch(
            f"/orders/admin/{order.id}",
            headers=admin_hdr,
            json={"total_eur": "100.00"},
        )
    ).status_code == 409

    # Смена статуса на SHIPPED и добавление трек-номера DHL на оплаченном заказе разрешены
    ship_res = await client_for_tests.patch(
        f"/orders/admin/{order.id}/status",
        headers=admin_hdr,
        json={"status": "shipped", "tracking_number": "00340434161094042557"},
    )
    assert ship_res.status_code == 200
    shipped_dto = OrderResponseDTO.model_validate(ship_res.json())
    assert shipped_dto.status == OrderStatus.SHIPPED
    assert shipped_dto.shipped_at is not None
    assert shipped_dto.tracking_number == "00340434161094042557"
    assert "piececode=00340434161094042557" in (shipped_dto.tracking_url or "")


@pytest.mark.asyncio
async def test_free_shipping_isolation_and_admin_filters_unpaid_edit(
    client_for_tests,
    create_user_fixture,
    orders_seed,
):
    _, token_a = await create_user_fixture(new_user=CreateUserFixtureDTO(role=UserRole.USER))
    _, token_b = await create_user_fixture(new_user=CreateUserFixtureDTO(role=UserRole.USER))
    _, admin_token = await create_user_fixture(new_user=CreateUserFixtureDTO(role=UserRole.ADMIN))
    hdr_a = {"Authorization": f"Bearer {token_a}"}
    hdr_b = {"Authorization": f"Bearer {token_b}"}
    admin_hdr = {"Authorization": f"Bearer {admin_token}"}

    # DE заказ на 150 € -> бесплатная доставка
    await client_for_tests.post(
        "/cart/items",
        headers=hdr_a,
        json={
            "item_type": "catalog",
            "product_id": orders_seed["shackle"].id,
            "variant_id": orders_seed["shackle_var"].id,
            "quantity": 6,  # 150.00 €
        },
    )
    de_order = OrderResponseDTO.model_validate(
        (
            await client_for_tests.post(
                "/orders?locale=en",
                headers=hdr_a,
                json={
                    "shipping_country_code": "DE",
                    "shipping_city": "Munich",
                    "shipping_postal_code": "80331",
                    "shipping_street": "Marienplatz 1",
                },
            )
        ).json()
    )
    assert de_order.shipping_eur == Decimal("0.00")
    assert de_order.free_shipping_applied is True
    assert de_order.locale == "eng"

    # FR заказ на 150 € (< 450 € EU) -> платная доставка 14.49 €
    await client_for_tests.post(
        "/cart/items",
        headers=hdr_b,
        json={
            "item_type": "catalog",
            "product_id": orders_seed["shackle"].id,
            "variant_id": orders_seed["shackle_var"].id,
            "quantity": 6,  # 150.00 €, 1200 г + 300 г = 1500 г
        },
    )
    fr_order = OrderResponseDTO.model_validate(
        (
            await client_for_tests.post(
                "/orders",
                headers=hdr_b,
                json={
                    "shipping_country_code": "FR",
                    "shipping_city": "Paris",
                    "shipping_postal_code": "75001",
                    "shipping_street": "Rue de Rivoli 1",
                },
            )
        ).json()
    )
    assert fr_order.shipping_zone_code == "EU"
    assert fr_order.shipping_eur == Decimal("14.49")
    assert fr_order.total_eur == Decimal("164.49")
    assert fr_order.order_number != de_order.order_number

    # Изоляция и права доступа
    assert (await client_for_tests.get(f"/orders/me/{de_order.id}", headers=hdr_b)).status_code == 404
    assert (await client_for_tests.get("/orders/admin", headers=hdr_a)).status_code == 403
    my_list = OrderListResponseDTO.model_validate((await client_for_tests.get("/orders/me", headers=hdr_a)).json())
    assert my_list.total == 1
    assert my_list.items[0].id == de_order.id

    # На неоплаченном заказе админ может скорректировать shipping_eur -> total_eur и MwSt. пересчитаются
    assert (
        await client_for_tests.patch(f"/orders/admin/{fr_order.id}", headers=admin_hdr, json={})
    ).status_code == 400
    assert (
        await client_for_tests.patch(
            f"/orders/admin/{fr_order.id}",
            headers=admin_hdr,
            json={"shipping_eur": "10.00", "total_eur": "99.00"},
        )
    ).status_code == 400

    adj_res = await client_for_tests.patch(
        f"/orders/admin/{fr_order.id}",
        headers=admin_hdr,
        json={"shipping_eur": "10.00"},
    )
    assert adj_res.status_code == 200
    adj_dto = OrderResponseDTO.model_validate(adj_res.json())
    assert adj_dto.total_eur == Decimal("160.00")
    assert adj_dto.vat_amount_eur == Decimal("25.55")  # 160 - 160/1.19 = 25.546 -> 25.55

    # Админские фильтры и поиск
    list_res = await client_for_tests.get(
        f"/orders/admin?payment_status=pending&search={fr_order.order_number}",
        headers=admin_hdr,
    )
    assert list_res.status_code == 200
    filtered = OrderListResponseDTO.model_validate(list_res.json())
    assert filtered.total == 1
    assert filtered.items[0].id == fr_order.id
