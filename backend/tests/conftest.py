import os

# Tests must run against the test database; set before the app imports settings.
os.environ["APP_ENV"] = "test"
_test_url = os.environ.get("TEST_DATABASE_URL")
if not _test_url:
    raise RuntimeError("TEST_DATABASE_URL must be set; tests never fall back to DATABASE_URL")
if not _test_url.rsplit("/", 1)[-1].split("?")[0].endswith("_test"):
    raise RuntimeError("TEST_DATABASE_URL must point to a database whose name ends with _test")
os.environ["DATABASE_URL"] = _test_url

import asyncio

import httpx
import pytest
import pytest_asyncio
from alembic import command
from alembic.config import Config
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app import db as app_db
from app.config import get_settings
from app.main import app


def _assert_test_db() -> None:
    name = app_db.engine.url.database or ""
    assert name.endswith("_test"), f"refusing to touch non-test database {name!r}"


def _alembic_upgrade() -> None:
    cfg = Config("alembic.ini")
    cfg.set_main_option("sqlalchemy.url", app_db.engine.url.render_as_string(hide_password=False))
    command.upgrade(cfg, "head")


@pytest_asyncio.fixture(scope="session", autouse=True)
async def _schema():
    _assert_test_db()
    # Start from an empty schema, then migrate to head (same path as production).
    async with app_db.engine.begin() as conn:
        await conn.execute(text("DROP SCHEMA public CASCADE"))
        await conn.execute(text("CREATE SCHEMA public"))
    await asyncio.to_thread(_alembic_upgrade)
    yield
    await app_db.engine.dispose()


@pytest_asyncio.fixture(autouse=True)
async def _clean_db():
    yield
    _assert_test_db()
    tables = [t.name for t in app_db.Base.metadata.sorted_tables]
    if tables:
        async with app_db.engine.begin() as conn:
            names = ", ".join(f'"{n}"' for n in tables)
            await conn.execute(text(f"TRUNCATE {names} RESTART IDENTITY CASCADE"))


@pytest.fixture(autouse=True)
def _data_dir(tmp_path, monkeypatch):
    monkeypatch.setattr(get_settings(), "data_dir", tmp_path)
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


async def make_user(
    db,
    email,
    *,
    password="parola-12345",
    system_role="user",
    is_active=True,
    department=None,
    role=None,
):
    from app.models import User
    from app.security.passwords import hash_password
    from app.text import normalize_email

    user = User(
        email=normalize_email(email),
        full_name=email.split("@")[0].title(),
        password_hash=hash_password(password) if password is not None else None,
        system_role=system_role,
        is_active=is_active,
        department_id=department.id if department is not None else None,
        role_id=role.id if role is not None else None,
    )
    db.add(user)
    await db.commit()
    await db.refresh(user)
    return user


async def login(client, email, password="parola-12345") -> None:
    r = await client.post("/api/auth/login", json={"email": email, "password": password})
    assert r.status_code == 200, r.text


@pytest_asyncio.fixture
async def admin_client(db):
    """A logged-in admin on its own AsyncClient (cookies not shared with `client`)."""
    await make_user(db, "admin@x.com", system_role="admin")
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(
        transport=transport,
        base_url="http://test",
        headers={"X-Requested-With": "hareket-ai"},
    ) as c:
        await login(c, "admin@x.com")
        yield c
