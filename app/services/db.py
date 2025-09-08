import asyncpg
from typing import Optional
from app.config import settings


_pool: Optional[asyncpg.Pool] = None


async def get_pool() -> asyncpg.pool.Pool:
    global _pool
    if _pool is None:
        _pool = await asyncpg.create_pool(
            dsn=settings.pms_db_url, min_size=1, max_size=5
        )
    return _pool


async def close_pool():
    global _pool
    if _pool is not None:
        await _pool.close()
        _pool = None
