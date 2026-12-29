from datetime import datetime, timedelta, UTC
from decimal import Decimal

import pytest
import pytest_asyncio
from sqlalchemy import func, select

from src.modules.base.database_model import Language
from src.modules.cart.hashing import hash_guest_token
from src.modules.cart.models import Cart, CartItemType
from src.modules.cart.models_dto import (
    CartCountResponseDTO,
    CartMergeResponseDTO,
    CartResponseDTO,
)
from src.modules.cart.repository import CartItemRepository, CartRepository
from src.modules.cart.service import (
    GUEST_CART_COOKIE_NAME,
    GUEST_CART_HEADER_NAME,
    CartService,
)
from src.modules.configurator_extra.models import BillingType
from src.modules.configurator_setting.models import Currency
from src.modules.products.models import PriceUnit, ProductType
from src.modules.splice_types.models import SpliceCategory, SpliceVisualType
from src.modules.users.models import UserRole
from tests.modules.cart.fixtures.models_dto import CreateCartFixtureDTO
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
from tests.modules.product_images.fixtures.models_dto import (
    CreateProductImageFixtureDTO,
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
from tests.modules.splice_materials.fixtures.models_dto import (
    CreateSpliceMaterialFixtureDTO,
)
from tests.modules.splice_prices.fixtures.models_dto import (
    CreateSplicePriceRuleFixtureDTO,
)
from tests.modules.splice_types.fixtures.models_dto import CreateSpliceTypeFixtureDTO
from tests.modules.users.fixtures.models_dto import CreateUserFixtureDTO


@pytest_asyncio.fixture
async def cart_seed(
    seed_default_shipping_fixture,
    create_configurator_setting_fixture,
    create_color_fixture,
    create_material_group_fixture,
    create_splice_material_fixture,
    create_splice_type_fixture,
    create_splice_price_rule_fixture,
    create_product_fixture,
    create_product_image_fixture,
    create_rope_product_fixture,
    create_rope_variant_fixture,
    create_rope_product_color_fixture,
    create_rope_allowed_splice_fixture,
    create_configurator_extra_fixture,
):
    """Создаёт минимальный каталог, конфигуратор канатов, услуги, опции, настройки и тарифы DHL."""
    await seed_default_shipping_fixture()

    await create_configurator_setting_fixture(
        CreateConfiguratorSettingFixtureDTO(
            min_length_m=1.0,
            max_length_m=200.0,
            splice_allowance_until_mm=12.0,
            splice_allowance_until_m=0.6,
            splice_allowance_over_m=1.0,
            urgent_surcharge_per_splice=10.0,
            urgent_max_splices=4,
            standard_turnaround_hours=72,
            urgent_turnaround_hours=24,
            currency=Currency.EUR,
            vat_rate=19.0,
            vat_note="inkl. 19% MwSt.",
        )
    )

    color_blue = await create_color_fixture(
        CreateColorFixtureDTO(
            code="blue",
            hex="#0000FF",
            index=1,
            is_active=True,
            locale=Language.GER,
            name="Blau",
        )
    )
    color_red = await create_color_fixture(
        CreateColorFixtureDTO(
            code="red",
            hex="#FF0000",
            index=2,
            is_active=True,
            locale=Language.GER,
            name="Rot",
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
    splice_type = await create_splice_type_fixture(
        CreateSpliceTypeFixtureDTO(
            code="endless_splice",
            category=SpliceCategory.SPLICE,
            visual_type=SpliceVisualType.ENDLESS_SPLICE,
            index=2,
            is_active=True,
            locale=Language.GER,
            name="Endlosspleiß",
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
    await create_splice_price_rule_fixture(
        CreateSplicePriceRuleFixtureDTO(
            splice_type_id=splice_type.id,
            splice_material_id=splice_mat.id,
            diameter_from_mm=4.0,
            diameter_to_mm=20.0,
            price=35.0,
            is_active=True,
        )
    )

    # 1. Канат для конфигуратора (с неактивным первым изображением и is_main=True вторым)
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
    await create_product_image_fixture(
        CreateProductImageFixtureDTO(
            product_id=rope.id,
            image_url="/media/inactive.jpg",
            is_main=False,
            index=0,
            is_active=False,
        )
    )
    await create_product_image_fixture(
        CreateProductImageFixtureDTO(
            product_id=rope.id,
            image_url="/media/main-rope.jpg",
            is_main=True,
            index=1,
            is_active=True,
        )
    )
    rope_var_10 = await create_rope_variant_fixture(
        CreateRopeVariantFixtureDTO(
            product_id=rope.id,
            variant_name="10 mm",
            size_value=10.0,
            weight_g=80.0,
            price=5.0,
            is_active=True,
        )
    )
    rope_var_14 = await create_rope_variant_fixture(
        CreateRopeVariantFixtureDTO(
            product_id=rope.id,
            variant_name="14 mm",
            size_value=14.0,
            weight_g=120.0,
            price=10.0,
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
            color_id=color_blue.id,
            index=0,
        )
    )
    await create_rope_allowed_splice_fixture(
        CreateRopeAllowedSpliceFixtureDTO(
            product_id=rope.id,
            splice_type_id=loop_type.id,
        )
    )
    await create_rope_allowed_splice_fixture(
        CreateRopeAllowedSpliceFixtureDTO(
            product_id=rope.id,
            splice_type_id=splice_type.id,
        )
    )

    # 2. Штучный товар каталога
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
            weight_g=150.0,
            price=25.0,
            is_active=True,
        )
    )

    # 3. Метражный товар каталога
    meter_product = await create_product_fixture(
        CreateProductFixtureDTO(
            slug="polyester-line",
            product_type=ProductType.ROPE.value,
            price_unit=PriceUnit.METER.value,
            has_configurator=False,
            is_active=True,
            locale=Language.GER,
            name="Polyester Leine",
        )
    )
    meter_var = await create_rope_variant_fixture(
        CreateRopeVariantFixtureDTO(
            product_id=meter_product.id,
            variant_name="8 mm",
            size_value=8.0,
            weight_g=50.0,
            price=2.0,
            is_active=True,
        )
    )

    # 4. Доп. опции всех 4 типов тарификации
    extra_fixed = await create_configurator_extra_fixture(
        CreateConfiguratorExtraFixtureDTO(
            code="setup_fee",
            price=12.0,
            billing_type=BillingType.FIXED,
            index=1,
            is_active=True,
            locale=Language.GER,
            name="Setup",
        )
    )
    extra_item = await create_configurator_extra_fixture(
        CreateConfiguratorExtraFixtureDTO(
            code="label",
            price=3.0,
            billing_type=BillingType.PER_ITEM,
            index=2,
            is_active=True,
            locale=Language.GER,
            name="Label",
        )
    )
    extra_meter = await create_configurator_extra_fixture(
        CreateConfiguratorExtraFixtureDTO(
            code="coating",
            price=1.5,
            billing_type=BillingType.PER_METER,
            index=3,
            is_active=True,
            locale=Language.GER,
            name="Coating",
        )
    )
    extra_loop = await create_configurator_extra_fixture(
        CreateConfiguratorExtraFixtureDTO(
            code="thimble",
            price=6.0,
            billing_type=BillingType.PER_LOOP,
            index=4,
            is_active=True,
            locale=Language.GER,
            name="Kausche",
        )
    )

    return {
        "color_blue": color_blue,
        "color_red": color_red,
        "splice_mat": splice_mat,
        "loop_type": loop_type,
        "splice_type": splice_type,
        "rope": rope,
        "rope_var_10": rope_var_10,
        "rope_var_14": rope_var_14,
        "shackle": shackle,
        "shackle_var": shackle_var,
        "meter_product": meter_product,
        "meter_var": meter_var,
        "extra_fixed": extra_fixed,
        "extra_item": extra_item,
        "extra_meter": extra_meter,
        "extra_loop": extra_loop,
    }


@pytest.mark.asyncio
async def test_guest_cart_count_no_db_row_and_cookie_header_flow(
    session_db,
    client_for_tests,
    cart_seed,
):
    # Пустой гость: /cart/count не создаёт запись в БД
    count_res = await client_for_tests.get("/cart/count")
    assert count_res.status_code == 200
    assert CartCountResponseDTO.model_validate(count_res.json()).items_count == 0
    assert (await session_db.scalar(select(func.count(Cart.id)))) == 0

    empty_res = await client_for_tests.get("/cart")
    assert empty_res.status_code == 200
    empty_dto = CartResponseDTO.model_validate(empty_res.json())
    assert empty_dto.is_guest is True
    assert empty_dto.items == []
    assert (await session_db.scalar(select(func.count(Cart.id)))) == 0

    # Добавляем штучный товар -> создаётся гостевая корзина и выставляется HttpOnly cookie
    add_res = await client_for_tests.post(
        "/cart/items?country_code=DE",
        json={
            "item_type": "catalog",
            "product_id": cart_seed["shackle"].id,
            "variant_id": cart_seed["shackle_var"].id,
            "quantity": 2,
        },
    )
    assert add_res.status_code == 201
    set_cookie = add_res.headers.get("set-cookie", "")
    assert GUEST_CART_COOKIE_NAME in set_cookie
    assert "httponly" in set_cookie.lower()
    assert "samesite=lax" in set_cookie.lower()

    raw_token = add_res.cookies.get(GUEST_CART_COOKIE_NAME)
    assert raw_token
    db_cart = await session_db.scalar(select(Cart))
    assert db_cart is not None
    assert db_cart.user_id is None
    assert db_cart.guest_token_hash == hash_guest_token(raw_token)
    assert db_cart.guest_token_hash != raw_token

    dto = CartResponseDTO.model_validate(add_res.json())
    assert dto.is_guest is True
    assert dto.subtotal_eur == Decimal("50.00")
    assert dto.total_weight_g == 300
    assert dto.shipping_preview is not None
    assert dto.shipping_preview.shipping_eur == Decimal("6.19")

    item_id = dto.items[0].id

    # Работает через X-Cart-Token без cookie
    client_for_tests.cookies.clear()
    hdr_res = await client_for_tests.get(
        "/cart",
        headers={GUEST_CART_HEADER_NAME: raw_token},
    )
    assert hdr_res.status_code == 200
    assert CartResponseDTO.model_validate(hdr_res.json()).total_quantity == 2

    # PATCH и DELETE через header
    patch_res = await client_for_tests.patch(
        f"/cart/items/{item_id}",
        headers={GUEST_CART_HEADER_NAME: raw_token},
        json={"quantity": 4},
    )
    assert patch_res.status_code == 200
    patched = CartResponseDTO.model_validate(patch_res.json())
    assert patched.subtotal_eur == Decimal("100.00")

    del_res = await client_for_tests.delete(
        f"/cart/items/{item_id}",
        headers={GUEST_CART_HEADER_NAME: raw_token},
    )
    assert del_res.status_code == 200
    assert CartResponseDTO.model_validate(del_res.json()).items == []

    # Повторное добавление + полная очистка
    await client_for_tests.post(
        "/cart/items",
        headers={GUEST_CART_HEADER_NAME: raw_token},
        json={
            "item_type": "catalog",
            "product_id": cart_seed["shackle"].id,
            "variant_id": cart_seed["shackle_var"].id,
            "quantity": 1,
        },
    )
    clr_res = await client_for_tests.delete("/cart", headers={GUEST_CART_HEADER_NAME: raw_token})
    assert clr_res.status_code == 200
    assert CartResponseDTO.model_validate(clr_res.json()).items_count == 0


@pytest.mark.asyncio
async def test_dedup_config_hash_and_all_item_types_pricing(
    client_for_tests,
    cart_seed,
):
    # 1. piece catalog: length_m=null и length_m=5 должны схлопнуться в одну позицию
    r1 = await client_for_tests.post(
        "/cart/items",
        json={
            "item_type": "catalog",
            "product_id": cart_seed["shackle"].id,
            "variant_id": cart_seed["shackle_var"].id,
            "quantity": 1,
        },
    )
    assert r1.status_code == 201
    token = r1.cookies.get(GUEST_CART_COOKIE_NAME)

    r2 = await client_for_tests.post(
        "/cart/items",
        headers={GUEST_CART_HEADER_NAME: token},
        json={
            "item_type": "catalog",
            "product_id": cart_seed["shackle"].id,
            "variant_id": cart_seed["shackle_var"].id,
            "length_m": 5,
            "quantity": 2,
        },
    )
    assert r2.status_code == 201
    dto_r2 = CartResponseDTO.model_validate(r2.json())
    assert dto_r2.items_count == 1
    assert dto_r2.items[0].quantity == 3
    assert dto_r2.items[0].total_eur == Decimal("75.00")

    # 2. meter catalog: проверяет обязательность length_m и расчёт веса
    bad_meter = await client_for_tests.post(
        "/cart/items",
        headers={GUEST_CART_HEADER_NAME: token},
        json={
            "item_type": "catalog",
            "product_id": cart_seed["meter_product"].id,
            "variant_id": cart_seed["meter_var"].id,
            "quantity": 1,
        },
    )
    assert bad_meter.status_code == 400

    ok_meter = await client_for_tests.post(
        "/cart/items",
        headers={GUEST_CART_HEADER_NAME: token},
        json={
            "item_type": "catalog",
            "product_id": cart_seed["meter_product"].id,
            "variant_id": cart_seed["meter_var"].id,
            "length_m": 10,
            "quantity": 2,
        },
    )
    assert ok_meter.status_code == 201
    meter_item = next(
        i for i in CartResponseDTO.model_validate(ok_meter.json()).items
        if i.product_id == cart_seed["meter_product"].id
    )
    assert meter_item.total_eur == Decimal("40.00")
    assert meter_item.weight_g == 1000  # 50г * 10м * 2шт

    # 3. rope_config: 10mm (<=12mm => allowance 0.6m per splice), 2 loops, extras (FIXED+PER_ITEM+PER_METER+PER_LOOP)
    rope_payload = {
        "item_type": "rope_config",
        "product_id": cart_seed["rope"].id,
        "color_id": cart_seed["color_blue"].id,
        "diameter_mm": 10,
        "length_m": 10,
        "quantity": 1,
        "end_a_type_id": cart_seed["loop_type"].id,
        "end_a_eye_size_cm": 15,
        "end_b_type_id": cart_seed["loop_type"].id,
        "end_b_eye_size_cm": 15,
        "extra_ids": [
            cart_seed["extra_loop"].id,
            cart_seed["extra_fixed"].id,
            cart_seed["extra_meter"].id,
            cart_seed["extra_item"].id,
            cart_seed["extra_fixed"].id,
        ],
    }
    rope_res = await client_for_tests.post(
        "/cart/items",
        headers={GUEST_CART_HEADER_NAME: token},
        json=rope_payload,
    )
    assert rope_res.status_code == 201

    # Повторное добавление с 10.0 и переставленными extra_ids должно дедуплицироваться
    rope_payload_dup = {
        **rope_payload,
        "diameter_mm": 10.0,
        "length_m": 10.0,
        "extra_ids": [
            cart_seed["extra_fixed"].id,
            cart_seed["extra_item"].id,
            cart_seed["extra_meter"].id,
            cart_seed["extra_loop"].id,
        ],
    }
    rope_res_2 = await client_for_tests.post(
        "/cart/items?country_code=DE",
        headers={GUEST_CART_HEADER_NAME: token},
        json=rope_payload_dup,
    )
    assert rope_res_2.status_code == 201
    cart_dto = CartResponseDTO.model_validate(rope_res_2.json())
    rope_items = [i for i in cart_dto.items if i.item_type == CartItemType.ROPE_CONFIG]
    assert len(rope_items) == 1
    ri = rope_items[0]
    assert ri.quantity == 2
    assert ri.image_url == "/media/main-rope.jpg"  # не /media/inactive.jpg!
    assert ri.allowance_m == Decimal("1.20")       # 2 * 0.60
    assert ri.effective_length_m == Decimal("11.20")
    assert ri.splices_count == 4                   # 2 * 2
    assert ri.weight_g == 1792                     # 80 * 11.2 * 2
    # rope_cost = 5.00 * 11.20 * 2 = 112.00; end_a = 20*2 = 40; end_b = 40 -> base = 192.00
    assert ri.base_cost_eur == Decimal("192.00")
    # extras: fixed=12, per_item=3*2=6, per_meter=1.5*10*2=30, per_loop=6*4=24 -> 72.00
    assert ri.extras_cost_eur == Decimal("72.00")
    assert ri.total_eur == Decimal("264.00")

    # 4. Второй rope_config (14mm -> allowance 1.0m per splice) с тем же FIXED extra -> FIXED дедуплицируется
    rope14_res = await client_for_tests.post(
        "/cart/items",
        headers={GUEST_CART_HEADER_NAME: token},
        json={
            "item_type": "rope_config",
            "product_id": cart_seed["rope"].id,
            "color_id": cart_seed["color_blue"].id,
            "diameter_mm": 14,
            "length_m": 5,
            "quantity": 1,
            "end_a_type_id": cart_seed["loop_type"].id,
            "extra_ids": [cart_seed["extra_fixed"].id],
        },
    )
    assert rope14_res.status_code == 201
    cart_dto2 = CartResponseDTO.model_validate(rope14_res.json())
    ri14 = next(i for i in cart_dto2.items if i.diameter_mm == Decimal("14.00"))
    assert ri14.allowance_m == Decimal("1.00")
    assert ri14.effective_length_m == Decimal("6.00")
    fixed_extra = next(e for e in ri14.extras if e.code == "setup_fee")
    assert fixed_extra.deduplicated is True
    assert fixed_extra.total_eur == Decimal("0.00")
    assert ri14.extras_cost_eur == Decimal("0.00")


@pytest.mark.asyncio
async def test_service_items_customer_rope_force_parcel_and_shipping_thresholds(
    client_for_tests,
    cart_seed,
):
    # service_loop отклоняет категорию SPLICE
    bad_loop = await client_for_tests.post(
        "/cart/items",
        json={
            "item_type": "service_loop",
            "splice_type_id": cart_seed["splice_type"].id,
            "splice_material_id": cart_seed["splice_mat"].id,
            "diameter_mm": 10,
            "quantity": 1,
        },
    )
    assert bad_loop.status_code == 400

    # PER_METER extra на услуге отклоняется
    bad_extra = await client_for_tests.post(
        "/cart/items",
        json={
            "item_type": "service_splice",
            "splice_type_id": cart_seed["splice_type"].id,
            "splice_material_id": cart_seed["splice_mat"].id,
            "diameter_mm": 10,
            "quantity": 1,
            "extra_ids": [cart_seed["extra_meter"].id],
        },
    )
    assert bad_extra.status_code == 400

    # service_splice с канатом клиента -> weight_g=0, force_parcel=True -> мин. тариф DHL
    add_res = await client_for_tests.post(
        "/cart/items?country_code=DE",
        json={
            "item_type": "service_splice",
            "splice_type_id": cart_seed["splice_type"].id,
            "splice_material_id": cart_seed["splice_mat"].id,
            "diameter_mm": 10,
            "quantity": 1,
        },
    )
    assert add_res.status_code == 201
    token = add_res.cookies.get(GUEST_CART_COOKIE_NAME)
    de_dto = CartResponseDTO.model_validate(add_res.json())
    assert de_dto.has_customer_rope is True
    assert de_dto.is_shipping_estimated is True
    assert de_dto.total_weight_g == 0
    assert de_dto.subtotal_eur == Decimal("35.00")
    assert de_dto.shipping_preview is not None
    assert de_dto.shipping_preview.packaging_weight_g == 300
    assert de_dto.shipping_preview.shipping_eur == Decimal("6.19")

    # CZ -> 14.49 €
    cz_res = await client_for_tests.get("/cart?country_code=CZ", headers={GUEST_CART_HEADER_NAME: token})
    assert cz_res.status_code == 200
    assert CartResponseDTO.model_validate(cz_res.json()).shipping_preview.shipping_eur == Decimal("14.49")

    # FR (EU default) -> 14.49 €, порог 450 €
    fr_res = await client_for_tests.get("/cart?country_code=FR", headers={GUEST_CART_HEADER_NAME: token})
    assert fr_res.status_code == 200
    fr_dto = CartResponseDTO.model_validate(fr_res.json())
    assert fr_dto.shipping_preview.zone_code == "EU"
    assert fr_dto.shipping_preview.shipping_eur == Decimal("14.49")
    assert fr_dto.shipping_preview.free_shipping_threshold_eur == Decimal("450.00")

    # US (вне ЕС) -> shipping_preview=None
    us_res = await client_for_tests.get("/cart?country_code=US", headers={GUEST_CART_HEADER_NAME: token})
    assert us_res.status_code == 200
    assert CartResponseDTO.model_validate(us_res.json()).shipping_preview is None


@pytest.mark.asyncio
async def test_cart_level_urgency_and_vat_calculation(
    session_db,
    client_for_tests,
    cart_seed,
):
    # Гость пытается добавить первую позицию с is_urgent=True и 6 сплетами (> urgent_max_splices=4) -> 400 и корзина не создаётся
    too_many = await client_for_tests.post(
        "/cart/items",
        json={
            "item_type": "service_loop",
            "splice_type_id": cart_seed["loop_type"].id,
            "splice_material_id": cart_seed["splice_mat"].id,
            "diameter_mm": 10,
            "quantity": 6,
            "is_urgent": True,
        },
    )
    assert too_many.status_code == 400
    assert too_many.cookies.get(GUEST_CART_COOKIE_NAME) is None
    assert (await session_db.scalar(select(func.count(Cart.id)))) == 0

    # Каталожный товар (0 сплетов) + is_urgent=True -> минимальная доплата 1 * 10 = 10 €
    add_cat = await client_for_tests.post(
        "/cart/items",
        json={
            "item_type": "catalog",
            "product_id": cart_seed["shackle"].id,
            "variant_id": cart_seed["shackle_var"].id,
            "quantity": 4,  # 100.00 €
        },
    )
    assert add_cat.status_code == 201
    token = add_cat.cookies.get(GUEST_CART_COOKIE_NAME)

    urg_on = await client_for_tests.patch(
        "/cart",
        headers={GUEST_CART_HEADER_NAME: token},
        json={"is_urgent": True},
    )
    assert urg_on.status_code == 200
    urg_dto = CartResponseDTO.model_validate(urg_on.json())
    assert urg_dto.is_urgent is True
    assert urg_dto.urgent_surcharge_eur == Decimal("10.00")
    assert urg_dto.total_eur == Decimal("110.00")
    # 110 - (110 / 1.19) = 17.56
    assert urg_dto.vat_amount_eur == Decimal("17.56")

    # Добавляем 3 сплета -> 3 * 10 = 30.00 €
    add_srv = await client_for_tests.post(
        "/cart/items",
        headers={GUEST_CART_HEADER_NAME: token},
        json={
            "item_type": "service_loop",
            "splice_type_id": cart_seed["loop_type"].id,
            "splice_material_id": cart_seed["splice_mat"].id,
            "diameter_mm": 10,
            "quantity": 3,
        },
    )
    assert add_srv.status_code == 201
    srv_dto = CartResponseDTO.model_validate(add_srv.json())
    assert srv_dto.total_splices == 3
    assert srv_dto.urgent_surcharge_eur == Decimal("30.00")
    srv_item_id = next(i.id for i in srv_dto.items if i.item_type == CartItemType.SERVICE_LOOP)

    # Попытка увеличить до 5 сплетов (> 4) при включённом is_urgent -> 400
    over_patch = await client_for_tests.patch(
        f"/cart/items/{srv_item_id}",
        headers={GUEST_CART_HEADER_NAME: token},
        json={"quantity": 5},
    )
    assert over_patch.status_code == 400

    # Выключаем срочность -> доплата 0, можно увеличить до 5
    urg_off = await client_for_tests.patch(
        "/cart",
        headers={GUEST_CART_HEADER_NAME: token},
        json={"is_urgent": False},
    )
    assert urg_off.status_code == 200
    assert CartResponseDTO.model_validate(urg_off.json()).urgent_surcharge_eur == Decimal("0.00")

    ok_patch = await client_for_tests.patch(
        f"/cart/items/{srv_item_id}",
        headers={GUEST_CART_HEADER_NAME: token},
        json={"quantity": 5},
    )
    assert ok_patch.status_code == 200

    # Повторно включить срочность с 5 сплетами -> 400
    urg_fail = await client_for_tests.patch(
        "/cart",
        headers={GUEST_CART_HEADER_NAME: token},
        json={"is_urgent": True},
    )
    assert urg_fail.status_code == 400


@pytest.mark.asyncio
async def test_merge_cart_db_and_localstorage_plus_urgent_warning(
    session_db,
    client_for_tests,
    create_user_fixture,
    cart_seed,
):
    # Гостю запрещено вызывать /cart/merge
    unauth = await client_for_tests.post("/cart/merge")
    assert unauth.status_code == 401

    _, user_token = await create_user_fixture(new_user=CreateUserFixtureDTO(role=UserRole.USER))
    user_hdr = {"Authorization": f"Bearer {user_token}"}

    # У пользователя уже есть 1 шэкэл и 2 петли (is_urgent=True)
    await client_for_tests.post(
        "/cart/items",
        headers=user_hdr,
        json={
            "item_type": "catalog",
            "product_id": cart_seed["shackle"].id,
            "variant_id": cart_seed["shackle_var"].id,
            "quantity": 1,
        },
    )
    await client_for_tests.post(
        "/cart/items",
        headers=user_hdr,
        json={
            "item_type": "service_loop",
            "splice_type_id": cart_seed["loop_type"].id,
            "splice_material_id": cart_seed["splice_mat"].id,
            "diameter_mm": 10,
            "quantity": 2,
            "is_urgent": True,
        },
    )

    # Гостевая корзина: дубликат шэкэла (qty=2) + 3 петли -> суммарно 5 > urgent_max_splices=4
    guest_add = await client_for_tests.post(
        "/cart/items",
        json={
            "item_type": "catalog",
            "product_id": cart_seed["shackle"].id,
            "variant_id": cart_seed["shackle_var"].id,
            "quantity": 2,
        },
    )
    guest_token = guest_add.cookies.get(GUEST_CART_COOKIE_NAME)
    await client_for_tests.post(
        "/cart/items",
        headers={GUEST_CART_HEADER_NAME: guest_token},
        json={
            "item_type": "service_loop",
            "splice_type_id": cart_seed["loop_type"].id,
            "splice_material_id": cart_seed["splice_mat"].id,
            "diameter_mm": 10,
            "quantity": 3,
        },
    )

    # Merge с cookie + items[] из localStorage (1 валидный + 1 невалидный с is_urgent=True)
    client_for_tests.cookies.set(GUEST_CART_COOKIE_NAME, guest_token)
    merge_res = await client_for_tests.post(
        "/cart/merge?country_code=DE",
        headers=user_hdr,
        json={
            "items": [
                {
                    "item_type": "catalog",
                    "product_id": cart_seed["meter_product"].id,
                    "variant_id": cart_seed["meter_var"].id,
                    "length_m": 5,
                    "quantity": 1,
                },
                {
                    "item_type": "catalog",
                    "product_id": 999999,
                    "variant_id": 999999,
                    "quantity": 1,
                    "is_urgent": True,
                },
            ]
        },
    )
    assert merge_res.status_code == 200
    merged = CartMergeResponseDTO.model_validate(merge_res.json())
    assert merged.is_guest is False
    assert merged.merged_count == 3
    assert len(merged.skipped_items) == 1
    assert merged.is_urgent is False
    assert any("Urgent processing was turned off" in w for w in merged.warnings)

    shackle_item = next(i for i in merged.items if i.product_id == cart_seed["shackle"].id)
    assert shackle_item.quantity == 3
    loop_item = next(i for i in merged.items if i.item_type == CartItemType.SERVICE_LOOP)
    assert loop_item.quantity == 5

    # Гостевая корзина удалена из БД, cookie очищена
    guest_hash = hash_guest_token(guest_token)
    assert await session_db.scalar(select(Cart).where(Cart.guest_token_hash == guest_hash)) is None
    assert 'rpl_cart_token=""' in merge_res.headers.get("set-cookie", "").lower() or "max-age=0" in merge_res.headers.get("set-cookie", "").lower()

    # Пустой POST /cart/merge без тела должен возвращать 200
    empty_merge = await client_for_tests.post("/cart/merge", headers=user_hdr)
    assert empty_merge.status_code == 200
    assert CartMergeResponseDTO.model_validate(empty_merge.json()).merged_count == 0


@pytest.mark.asyncio
async def test_cart_isolation_availability_and_expired_cleanup(
    session_db,
    client_for_tests,
    create_user_fixture,
    create_cart_fixture,
    cart_seed,
):
    _, token_a = await create_user_fixture(new_user=CreateUserFixtureDTO(role=UserRole.USER))
    _, token_b = await create_user_fixture(new_user=CreateUserFixtureDTO(role=UserRole.USER))
    _, admin_token = await create_user_fixture(new_user=CreateUserFixtureDTO(role=UserRole.ADMIN))

    res_a = await client_for_tests.post(
        "/cart/items",
        headers={"Authorization": f"Bearer {token_a}"},
        json={
            "item_type": "catalog",
            "product_id": cart_seed["shackle"].id,
            "variant_id": cart_seed["shackle_var"].id,
            "quantity": 2,
        },
    )
    item_id = CartResponseDTO.model_validate(res_a.json()).items[0].id

    # User B получает 404 при попытке изменить/удалить позицию User A
    assert (
        await client_for_tests.patch(
            f"/cart/items/{item_id}",
            headers={"Authorization": f"Bearer {token_b}"},
            json={"quantity": 1},
        )
    ).status_code == 404
    assert (
        await client_for_tests.delete(
            f"/cart/items/{item_id}",
            headers={"Authorization": f"Bearer {token_b}"},
        )
    ).status_code == 404

    # Деактивация товара помечает позицию недоступной и исключает из суммы
    deactivate_res = await client_for_tests.patch(
        f"/products/{cart_seed['shackle'].id}",
        headers={"Authorization": f"Bearer {admin_token}"},
        json={"is_active": False},
    )
    assert deactivate_res.status_code == 200

    after_res = await client_for_tests.get(
        "/cart?country_code=DE",
        headers={"Authorization": f"Bearer {token_a}"},
    )
    after_dto = CartResponseDTO.model_validate(after_res.json())
    assert after_dto.has_unavailable_items is True
    assert after_dto.items[0].is_available is False
    assert after_dto.subtotal_eur == Decimal("0.00")
    assert after_dto.total_weight_g == 0
    assert after_dto.shipping_preview is None

    # Очистка просроченных гостевых корзин удаляет только просроченные гостевые
    await create_cart_fixture(
        CreateCartFixtureDTO(
            guest_token_hash=hash_guest_token("expired-token"),
            expires_at=datetime.now(UTC) - timedelta(days=1),
        )
    )
    await create_cart_fixture(
        CreateCartFixtureDTO(
            guest_token_hash=hash_guest_token("active-token"),
            expires_at=datetime.now(UTC) + timedelta(days=10),
        )
    )

    service = CartService(
        cart_repo=CartRepository(session=session_db),
        cart_item_repo=CartItemRepository(session=session_db),
        pricing_service=None,  # type: ignore[arg-type]
        session_db=session_db,
    )
    deleted = await service.delete_expired_guest_carts()
    assert deleted == 1
    assert await session_db.scalar(select(Cart).where(Cart.guest_token_hash == hash_guest_token("expired-token"))) is None
    assert await session_db.scalar(select(Cart).where(Cart.guest_token_hash == hash_guest_token("active-token"))) is not None
    assert (await session_db.scalar(select(func.count(Cart.id)))) == 2  # active_guest + user_a cart
