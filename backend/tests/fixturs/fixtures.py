import os
import shutil
from typing import AsyncGenerator

import pytest_asyncio
from fastapi import FastAPI
from httpx import AsyncClient, ASGITransport

from helpers import test_crypto_context
from src.core.config import create_config, Config
from src.core.database.database import get_db
from src.core.redis import InMemoryAsyncRedis
from src.modules.api.app import init_fastapi_app
from src.modules.depends import get_config
from src.modules.users.depends import get_user_service
from src.modules.users.repository import UsersRepository
from src.modules.notifications.depends import get_notification_service
from src.modules.users.service import UsersService


class DummyNotificationService:
    """Mock-сервис уведомлений для тестов, предотвращающий deadlock фоновых задач с clearing_db."""
    async def get_settings(self):
        from datetime import datetime
        from src.modules.settings.models_dto import SettingsResponseDTO
        return SettingsResponseDTO(
            id=1,
            telegram_chat_id="-100123456789",
            telegram_notifications_enabled=True,
            email_notifications_enabled=True,
            manager_notification_email="manager@test.com",
            manager_email_notifications_enabled=True,
            company_name="Test Shop",
            site_url="https://test.com",
            created_at=datetime.now(),
            updated_at=datetime.now(),
        )

    async def notify_new_quote_request(self, quote, settings=None) -> None:
        pass

    async def notify_new_contact_request(self, contact, settings=None) -> None:
        pass

    async def send_test_telegram(self, chat_id=None):
        from src.modules.notifications.models_dto import TestNotificationResponseDTO
        return TestNotificationResponseDTO(
            success=True,
            message=f"Тестовое сообщение в Telegram успешно отправлено в чат {chat_id or '-100123456789'}.",
            target=chat_id or "-100123456789",
        )

    async def send_test_email(self, to_email=None):
        from src.modules.notifications.models_dto import TestNotificationResponseDTO
        return TestNotificationResponseDTO(
            success=True,
            message=f"Тестовое email-сообщение успешно отправлено на {to_email or 'manager@test.com'}.",
            target=to_email or "manager@test.com",
        )


@pytest_asyncio.fixture(scope="session", autouse=True)
async def lifespan_for_tests(app_fastapi: FastAPI, config_fix: Config,) -> AsyncGenerator[FastAPI, None]:
    app_fastapi.state.config = config_fix
    app_fastapi.state.cr_context = test_crypto_context
    app_fastapi.state.redis = InMemoryAsyncRedis()


@pytest_asyncio.fixture(scope="session")
async def app_fastapi() -> AsyncGenerator[FastAPI, None]:
    yield init_fastapi_app()


@pytest_asyncio.fixture(scope="session")
async def config_fix() -> AsyncGenerator[Config, None]:
    conf = create_config(postscript_for_paths="_tests")
    yield conf
    try:
        shutil.rmtree(conf.paths.media)
    except:
        pass


@pytest_asyncio.fixture
async def client_for_tests(
    not_open_session_db,
    app_fastapi: FastAPI,
    config_fix: Config,
):
    async with not_open_session_db() as session_db:
        request_user_service = UsersService(
            users_repo=UsersRepository(session=session_db),
            cr_context=test_crypto_context,
            session_db=session_db,
        )
        app_fastapi.dependency_overrides[get_db] = lambda: session_db # переопределяем Depends(get_db)
        app_fastapi.dependency_overrides[get_config] = lambda: config_fix
        app_fastapi.dependency_overrides[get_user_service] = lambda: request_user_service
        app_fastapi.dependency_overrides[get_notification_service] = lambda: DummyNotificationService()

        async with AsyncClient(transport=ASGITransport(app_fastapi), base_url="http://test") as ac:
            yield ac
