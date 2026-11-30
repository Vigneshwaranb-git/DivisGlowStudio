import os

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import text
from sqlalchemy.engine import make_url
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

from app.core.config import get_settings
from app.db.models import Base
from app.db.session import get_session
from app.main import app


@pytest.fixture
async def client():
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as c:
        yield c


def _test_database_url() -> str:
    """Tests never touch the dev/prod database: they use '<name>_test' (created on demand)."""
    explicit = os.environ.get("TEST_DATABASE_URL")
    url = make_url(explicit or get_settings().database_url)
    if not (url.database or "").endswith("_test"):
        if explicit:
            raise RuntimeError("TEST_DATABASE_URL must point at a database whose name ends in _test")
        url = url.set(database=f"{url.database}_test")
    return url.render_as_string(hide_password=False)


async def _ensure_database(url: str) -> None:
    target = make_url(url)
    admin = create_async_engine(
        target.set(database="postgres"), poolclass=NullPool, isolation_level="AUTOCOMMIT"
    )
    try:
        async with admin.connect() as conn:
            exists = await conn.scalar(
                text("SELECT 1 FROM pg_database WHERE datname = :n"), {"n": target.database}
            )
            if not exists:
                await conn.execute(text(f'CREATE DATABASE "{target.database}"'))
    finally:
        await admin.dispose()


@pytest.fixture
async def db():
    """Fresh schema on a throwaway '*_test' PostgreSQL database. Skips if unreachable."""
    url = _test_database_url()
    try:
        await _ensure_database(url)
        engine = create_async_engine(url, poolclass=NullPool)
        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.drop_all)
            await conn.run_sync(Base.metadata.create_all)
    except Exception as exc:  # noqa: BLE001
        pytest.skip(f"PostgreSQL not available: {exc.__class__.__name__}")
    factory = async_sessionmaker(engine, expire_on_commit=False)

    async def override():
        async with factory() as s:
            yield s

    app.dependency_overrides[get_session] = override
    yield factory
    app.dependency_overrides.pop(get_session, None)
    await engine.dispose()
