import asyncio

import httpx
from sqlalchemy import func, select

from app.main import app
from app.models import User

BODY = {"email": "Admin@Example.com", "full_name": "Ada Min", "password": "uzun-parola-123"}


def _new_client() -> httpx.AsyncClient:
    return httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app),
        base_url="http://test",
        headers={"X-Requested-With": "hareket-ai"},
    )


async def _user_count(db) -> int:
    return (await db.execute(select(func.count()).select_from(User))).scalar_one()


async def test_status_needs_admin_on_empty_db(client):
    r = await client.get("/api/setup/status")
    assert r.status_code == 200
    assert r.json() == {"needs_admin": True}


async def test_create_admin_logs_in(client):
    r = await client.post("/api/setup/admin", json=BODY)
    assert r.status_code == 201, r.text
    me = r.json()
    assert me["system_role"] == "admin"
    assert me["auth_provider"] == "local"
    assert me["email"] == "admin@example.com"
    assert (await client.get("/api/auth/me")).json()["id"] == me["id"]
    assert (await client.get("/api/setup/status")).json() == {"needs_admin": False}


async def test_second_setup_call_409(client, db):
    assert (await client.post("/api/setup/admin", json=BODY)).status_code == 201
    r = await client.post("/api/setup/admin", json={**BODY, "email": "other@example.com"})
    assert r.status_code == 409
    assert r.json() == {"detail": "setup_already_done"}
    assert await _user_count(db) == 1


async def test_setup_refused_when_any_user_exists(client, db):
    from tests.conftest import make_user

    await make_user(db, "someone@x.com")
    r = await client.post("/api/setup/admin", json=BODY)
    assert r.status_code == 409
    assert r.json() == {"detail": "setup_already_done"}


async def test_concurrent_setup_only_one_admin(db):
    async with _new_client() as a, _new_client() as b:
        r1, r2 = await asyncio.gather(
            a.post("/api/setup/admin", json=BODY),
            b.post("/api/setup/admin", json={**BODY, "email": "second@example.com"}),
        )
    assert sorted([r1.status_code, r2.status_code]) == [201, 409]
    assert await _user_count(db) == 1


async def test_weak_password_422(client, db):
    r = await client.post("/api/setup/admin", json={**BODY, "password": "kisa123"})
    assert r.status_code == 422
    assert r.json() == {"detail": "weak_password"}
    assert await _user_count(db) == 0


async def test_empty_full_name_422(client):
    r = await client.post("/api/setup/admin", json={**BODY, "full_name": "   "})
    assert r.status_code == 422
    assert r.json() == {"detail": "invalid_input"}


async def test_invalid_email_422(client):
    r = await client.post("/api/setup/admin", json={**BODY, "email": "not-an-email"})
    assert r.status_code == 422
    assert r.json() == {"detail": "invalid_input"}


async def test_setup_done_skips_hashing(client, monkeypatch):
    assert (await client.post("/api/setup/admin", json=BODY)).status_code == 201

    async def boom(_):
        raise AssertionError("hash_password must not be called")

    monkeypatch.setattr("app.setup.router.hash_password_async", boom)
    r = await client.post("/api/setup/admin", json={**BODY, "email": "o@example.com"})
    assert r.status_code == 409
    assert r.json() == {"detail": "setup_already_done"}


async def test_setup_field_length_limits(client):
    for body in (
        {**BODY, "full_name": "x" * 201},
        {**BODY, "password": "p" * 1025},
        {**BODY, "email": "a" * 310 + "@example.com"},
    ):
        r = await client.post("/api/setup/admin", json=body)
        assert r.status_code == 422 and r.json() == {"detail": "invalid_input"}
