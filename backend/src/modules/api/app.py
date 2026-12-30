import asyncio
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from slowapi.middleware import SlowAPIMiddleware
from passlib.context import CryptContext

from src.core.config import Config, create_config
from src.core.rate_limit import limiter
from src.core.redis import create_redis_client
from src.modules.api.exception_handler import register_exception_handlers
from src.modules.auth.views import router as auth_router
from src.modules.cart.views import router as cart_router
from src.modules.orders.views import router as orders_router
from src.modules.categories.views import router as categories_router
from src.modules.colors.views import router as colors_router
from src.modules.configurator_extra.views import (
    router as configurator_extras_router,
)
from src.modules.configurator_setting.views import (
    router as configurator_settings_router,
)
from src.modules.configurators.views import (
    router as configurators_router,
)
from src.modules.material_groups.views import router as material_groups_router
from src.modules.materials.views import router as materials_router
from src.modules.product_application.views import (
    router as product_applications_router,
)
from src.modules.product_images.views import router as product_images_router
from src.modules.product_specification.views import (
    router as product_specifications_router,
)
from src.modules.products.views import (
    router as products_router,
    catalog_router,
    api_catalog_router,
)
from src.modules.quote_requests.views import router as quote_requests_router
from src.modules.rope_allowed_splice.views import (
    router as rope_allowed_splices_router,
)
from src.modules.rope_product_color.views import (
    router as rope_product_colors_router,
)
from src.modules.rope_products.views import (
    router as rope_products_router,
    variants_router as rope_variants_router,
)
from src.modules.splice_materials.views import router as splice_materials_router
from src.modules.splice_prices.views import router as splice_prices_router
from src.modules.splice_types.views import router as splice_types_router
from src.modules.users.views import router as user_router
from src.modules.work_photos.views import router as work_photos_router
from src.modules.charity_photos.views import router as charity_photos_router
from src.modules.reviews.views import router as reviews_router
from src.modules.content_blocks.views import router as content_blocks_router
from src.modules.contact_requests.views import router as contact_requests_router
from src.modules.notifications.views import router as notifications_router
from src.modules.settings.views import router as settings_router
from src.modules.shipping.views import router as shipping_router
from src.tools.init_admin import init_admin
from src.tools.init_configurator_setting import init_configurator_setting
from src.tools.init_contact_request import init_contact_request
from src.tools.init_settings import init_settings
from src.tools.init_shipping import init_shipping


def _include_middlewares(app: FastAPI, config: Config) -> FastAPI:
    app.add_middleware(SlowAPIMiddleware)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=config.cors.allow_origins,
        allow_origin_regex=config.cors.allow_origin_regex,
        allow_credentials=config.cors.allow_credentials,
        allow_methods=config.cors.allow_methods,
        allow_headers=config.cors.allow_headers,
        expose_headers=config.cors.expose_headers,
    )
    return app


def _include_routers(app: FastAPI) -> FastAPI:
    app.include_router(auth_router)
    app.include_router(user_router)
    app.include_router(cart_router)
    app.include_router(orders_router)
    app.include_router(splice_types_router)
    app.include_router(splice_materials_router)
    app.include_router(splice_prices_router)
    app.include_router(colors_router)
    app.include_router(rope_product_colors_router)
    app.include_router(rope_allowed_splices_router)
    app.include_router(rope_products_router)
    app.include_router(rope_variants_router)
    app.include_router(material_groups_router)
    app.include_router(materials_router)
    app.include_router(quote_requests_router)
    app.include_router(configurator_extras_router)
    app.include_router(configurator_settings_router)
    app.include_router(configurators_router)
    app.include_router(categories_router)
    app.include_router(products_router)
    app.include_router(catalog_router)
    app.include_router(api_catalog_router)
    app.include_router(product_images_router)
    app.include_router(product_specifications_router)
    app.include_router(product_applications_router)
    app.include_router(work_photos_router)
    app.include_router(charity_photos_router)
    app.include_router(reviews_router)
    app.include_router(content_blocks_router)
    app.include_router(contact_requests_router)
    app.include_router(settings_router)
    app.include_router(shipping_router)
    app.include_router(notifications_router)
    return app

def init_fastapi_app() -> FastAPI:
    logging.getLogger("httpx").setLevel(logging.WARNING)
    logging.getLogger("httpcore").setLevel(logging.WARNING)
    config = create_config()

    is_prod = config.env.mode.upper() in ("PROD", "PRODUCTION")
    app = FastAPI(
        title="Rope shop",
        lifespan=lifespan,
        docs_url=None if is_prod else "/docs",
        redoc_url=None if is_prod else "/redoc",
        openapi_url=None if is_prod else "/openapi.json",
    )

    # Сохраняем единственный экземпляр конфигурации
    app.state.config = config
    app.state.limiter = limiter

    if not is_prod:
        app.mount(
            "/media",
            StaticFiles(directory=config.paths.media),
            name="media",
        )

    register_exception_handlers(app=app)
    _include_middlewares(app=app, config=config)
    _include_routers(app=app)

    return app


logger = logging.getLogger(__name__)
_CLEANUP_INTERVAL_SECONDS = 6 * 60 * 60


async def _periodic_cleanup_loop(config: Config) -> None:
    """Periodically deletes expired guest carts and expired refresh tokens."""
    from src.modules.cart.repository import CartRepository
    from src.modules.refresh_tokens.repository import RefreshTokenRepository

    while True:
        try:
            async with config.db_connection.session_local() as session:
                cart_repo = CartRepository(session=session)
                token_repo = RefreshTokenRepository(session=session)
                deleted_carts = await cart_repo.delete_expired_guest_carts()
                deleted_tokens = await token_repo.delete_expires_tokens()
                await session.commit()
                if deleted_carts or deleted_tokens:
                    logger.info(
                        "Periodic cleanup removed %s expired guest carts and %s expired refresh tokens.",
                        deleted_carts,
                        len(deleted_tokens),
                    )
        except asyncio.CancelledError:
            raise
        except Exception as exc:
            logger.error("Periodic cleanup failed: %s", type(exc).__name__)
        await asyncio.sleep(_CLEANUP_INTERVAL_SECONDS)


@asynccontextmanager
async def lifespan(app: FastAPI):
    config = app.state.config

    app.state.cr_context = CryptContext(
        schemes=["bcrypt"],
        deprecated="auto",
    )
    app.state.redis = create_redis_client(config=config)

    await init_configurator_setting(config=config)
    await init_admin(
        config=config,
        cr_context=app.state.cr_context,
    )
    await init_settings(config=config)
    await init_shipping(config=config)
    await init_contact_request(config=config)

    cleanup_task = None
    if config.env.mode.upper() != "TEST":
        cleanup_task = asyncio.create_task(_periodic_cleanup_loop(config))

    try:
        yield
    finally:
        if cleanup_task is not None:
            cleanup_task.cancel()
            try:
                await cleanup_task
            except asyncio.CancelledError:
                pass
        await app.state.redis.aclose()