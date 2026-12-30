import asyncio
import logging
import re

from sqlalchemy import text
from sqlalchemy.ext.asyncio import create_async_engine

from src.core.config import Config

# Не удалять. Используется для подгрузки всех моделей БД
from src.modules.db_models import *
from src.core.database.database import Base

_VALID_DB_NAME_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]{0,62}$")


async def create_database():
    """Создает базу данных и все таблицы в ней (только вне PROD)."""
    conf = Config()
    if conf.env.mode.upper() in ("PROD", "PRODUCTION"):
        raise RuntimeError("Refusing to run destructive creating_db script in PROD mode.")
    db_name = conf.env.db_name
    if not _VALID_DB_NAME_RE.match(db_name):
        raise ValueError(f"Invalid PostgreSQL database identifier: {db_name!r}")

    engine = create_async_engine(conf.db_connection.postgres_server_url, isolation_level="AUTOCOMMIT")

    try:
        # Проверяем существование базы данных и создаем если ее нет
        async with engine.connect() as conn:
            result = await conn.execute(
                text("SELECT 1 FROM pg_database WHERE datname = :db_name"),
                {"db_name": db_name},
            )
            database_exists = result.scalar() == 1

            if not database_exists:
                logging.info(f"Creating database {db_name}...")
                await conn.execute(text(f'CREATE DATABASE "{db_name}"'))
                logging.info(f"Database {db_name} created successfully")
            else:
                logging.info(f"Database {db_name} already exists")
    except Exception as e:
        logging.error(f"Error checking/creating database: {e}")
        raise
    finally:
        await engine.dispose()

    # создаем таблицы в целевой базе данных
    engine = create_async_engine(conf.db_connection.sql_db_url)
    try:
        async with engine.begin() as conn:
            logging.info("Cleaning obsolete tables and creating database tables...")
            await conn.execute(text("DROP TABLE IF EXISTS rope_variants CASCADE;"))
            await conn.execute(text("DROP TABLE IF EXISTS rope_product_colors CASCADE;"))
            await conn.execute(text("DROP TABLE IF EXISTS rope_products CASCADE;"))
            await conn.run_sync(Base.metadata.drop_all)
            await conn.run_sync(Base.metadata.create_all)
            logging.info("Database tables created successfully")
    except Exception as e:
        logging.error(f"Error creating tables: {e}")
        raise
    finally:
        await engine.dispose()


if __name__ == "__main__":
    asyncio.run(create_database())
