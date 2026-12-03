import os
import uuid

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import text
from sqlalchemy.engine import make_url
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

from app.core.config import get_settings
from app.core.ratelimit import limiter
from app.db.models import Base, User
from app.db.session import get_session
from app.main import app
from app.routers.deps import current_user


@pytest.fixture(autouse=True)
def razorpay_env(monkeypatch):
    """Razorpay TEST MODE credentials for every test. No test ever calls Razorpay's servers."""
    monkeypatch.setenv("RAZORPAY_KEY_ID", "rzp_test_key")
    monkeypatch.setenv("RAZORPAY_KEY_SECRET", "test_key_secret")
    monkeypatch.setenv("RAZORPAY_WEBHOOK_SECRET", "whsec_test_secret")
    monkeypatch.setenv("ENVIRONMENT", "local")
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()


@pytest.fixture(autouse=True)
def no_rate_limit():
    """Concurrency tests fire many requests from one 'IP'; rate limits are tested separately."""
    limiter.enabled = False
    yield
    limiter.enabled = True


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


@pytest.fixture
def as_user():
    """Act as a logged-in staff/owner. Returns a function: as_user("staff") -> User."""

    def use(role: str = "staff") -> User:
        user = User(id=uuid.uuid4(), name="Admin", email=f"{role}@example.com", password_hash="x", role=role)
        app.dependency_overrides[current_user] = lambda: user
        return user

    yield use
    app.dependency_overrides.pop(current_user, None)


async def _persist_user(db, role: str) -> User:
    async with db() as s:
        user = User(name=role.title(), email=f"{role}@example.com", password_hash="x", role=role)
        s.add(user)
        await s.commit()
    return user


@pytest.fixture
def login_as(db):
    """Act as a persisted user of the given role: `await login_as("owner")`."""

    async def use(role: str = "owner") -> User:
        user = await _persist_user(db, role)
        app.dependency_overrides[current_user] = lambda: user
        return user

    yield use
    app.dependency_overrides.pop(current_user, None)


@pytest.fixture
def spy(monkeypatch):
    """Record site-refresh (ISR revalidation) calls made by the admin routers."""
    calls: list[tuple[str, ...]] = []

    async def fake(*tags, **kw):
        calls.append(tuple(tags))
        return True

    import app.routers.admin.bookings as m_bookings
    import app.routers.admin.catalog as m_catalog
    import app.routers.admin.content as m_content

    for mod in (m_bookings, m_catalog, m_content):
        monkeypatch.setattr(mod, "revalidate", fake)
    return calls


@pytest.fixture
def spy_locations(monkeypatch):
    """Record site refreshes triggered by the location admin router."""
    calls: list[tuple[str, ...]] = []

    async def fake(*tags, **kw):
        calls.append(tuple(tags))
        return True

    import app.routers.admin.locations as m_locations

    monkeypatch.setattr(m_locations, "revalidate", fake)
    return calls
