import os

# Tests must run against the test database; set before the app imports settings.
os.environ["APP_ENV"] = "test"
os.environ["DATABASE_URL"] = os.environ.get("TEST_DATABASE_URL") or os.environ["DATABASE_URL"]

import httpx
import pytest
import pytest_asyncio
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app import db as app_db
from app.config import get_settings
from app.main import app


@pytest_asyncio.fixture(scope="session", autouse=True)
async def _schema():
    # Until Task 3 the schema comes from metadata; afterwards Alembic `upgrade head`.
    async with app_db.engine.begin() as conn:
        await conn.run_sync(app_db.Base.metadata.create_all)
    yield
    await app_db.engine.dispose()


@pytest_asyncio.fixture(autouse=True)
async def _clean_db():
    yield
    tables = [t.name for t in app_db.Base.metadata.sorted_tables]
    if tables:
        async with app_db.engine.begin() as conn:
            names = ", ".join(f'"{n}"' for n in tables)
            await conn.execute(text(f"TRUNCATE {names} RESTART IDENTITY CASCADE"))


@pytest.fixture(autouse=True)
def _data_dir(tmp_path):
    get_settings().data_dir = tmp_path
    yield


@pytest_asyncio.fixture
async def client():
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(
        transport=transport,
        base_url="http://test",
        headers={"X-Requested-With": "hareket-ai"},
    ) as c:
        yield c


@pytest_asyncio.fixture
async def db():
    async with app_db.SessionLocal() as session:
        assert isinstance(session, AsyncSession)
        yield session
