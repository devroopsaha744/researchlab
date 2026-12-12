from collections.abc import AsyncIterator

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.orm import DeclarativeBase
from sqlalchemy.pool import NullPool

from app.config import get_settings


class Base(DeclarativeBase):
    pass


def _normalize_url(url: str) -> str:
    # Hosted providers hand out postgres:// or postgresql:// URLs; we need the asyncpg driver.
    if url.startswith("postgres://"):
        url = "postgresql://" + url[len("postgres://") :]
    if url.startswith("postgresql://"):
        url = "postgresql+asyncpg://" + url[len("postgresql://") :]
    # asyncpg uses `ssl`, not libpq's `sslmode`; drop libpq-only params.
    if "?" in url:
        base, query = url.split("?", 1)
        params = [p for p in query.split("&") if p and not p.startswith(("sslmode=", "channel_binding="))]
        if "sslmode=require" in query and not any(p.startswith("ssl=") for p in params):
            params.append("ssl=require")
        url = base + ("?" + "&".join(params) if params else "")
    return url


settings = get_settings()
_engine_kwargs: dict = {"pool_pre_ping": True}
if settings.environment == "production":
    # NullPool keeps serverless deployments from holding stale connections between invocations.
    _engine_kwargs = {"poolclass": NullPool}
engine = create_async_engine(_normalize_url(settings.database_url), **_engine_kwargs)
SessionLocal = async_sessionmaker(engine, expire_on_commit=False)


async def get_session() -> AsyncIterator[AsyncSession]:
    async with SessionLocal() as session:
        yield session
