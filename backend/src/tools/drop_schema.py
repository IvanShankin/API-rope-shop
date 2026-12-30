import asyncio
import asyncpg
from src.core.config import Config


async def drop_schema():
    conf = Config()
    if conf.env.mode.upper() in ("PROD", "PRODUCTION"):
        raise RuntimeError("Refusing to drop schema in PROD mode.")
    url = conf.db_connection.sql_db_url.replace("postgresql+asyncpg", "postgresql")
    conn = await asyncpg.connect(url)
    try:
        await conn.execute("DROP SCHEMA public CASCADE; CREATE SCHEMA public;")
    finally:
        await conn.close()
    print("Schema dropped")


if __name__ == "__main__":
    asyncio.run(drop_schema())