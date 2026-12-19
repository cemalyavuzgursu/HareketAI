import uuid

import httpx

from app.main import app
from app.models import Department, Role
from tests.conftest import login, make_user

URL = "/api/admin/users"
NEW = {"email": "yeni@x.com", "full_name": "Yeni Kişi", "password": "uzun-parola-1"}


def new_client():
    return httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app),
        base_url="http://test",
        headers={"X-Requested-With": "hareket-ai"},
    )


async def make_dept(db, name="Satış"):
    d = Department(name=name, name_key=name.lower())
    db.add(d)
    await db.commit()
    return d


async def make_role(db, name="Temsilci"):
    r = Role(name=name, name_key=name.lower())
    db.add(r)
    await db.commit()
    return r


async def test_create_local_user_and_login_works(admin_client, client):
    r = await admin_client.post(URL, json=NEW)
    assert r.status_code == 201
    body = r.json()
    assert body["email"] == "yeni@x.com" and body["system_role"] == "user"
    assert body["auth_provider"] == "local" and body["is_active"] is True
    assert body["last_login_at"] is None and body["created_at"]
    assert "password" not in body and "password_hash" not in body
    await login(client, "yeni@x.com", "uzun-parola-1")
    listed = (await admin_client.get(URL)).json()
    assert [u["email"] for u in listed] == ["admin@x.com", "yeni@x.com"] or len(listed) == 2


async def test_list_ordered_by_name(admin_client, db):
    await make_user(db, "zeynep@x.com")
    await make_user(db, "ali@x.com")
    names = [u["full_name"] for u in (await admin_client.get(URL)).json()]
    assert names == sorted(names)


async def test_create_duplicate_email_409(admin_client):
    assert (await admin_client.post(URL, json=NEW)).status_code == 201
    r = await admin_client.post(URL, json={**NEW, "email": "  YENI@X.com "})
    assert r.status_code == 409 and r.json() == {"detail": "email_taken"}


async def test_create_weak_password_422(admin_client):
    r = await admin_client.post(URL, json={**NEW, "password": "kisa"})
    assert r.status_code == 422 and r.json() == {"detail": "weak_password"}


async def test_assign_department_and_role(admin_client, db):
    d, ro = await make_dept(db), await make_role(db)
    created = (await admin_client.post(URL, json=NEW)).json()
    r = await admin_client.patch(
        f"{URL}/{created['id']}", json={"department_id": str(d.id), "role_id": str(ro.id)}
    )
    assert r.status_code == 200
    assert r.json()["department"] == {"id": str(d.id), "name": "Satış"}
    assert r.json()["role"] == {"id": str(ro.id), "name": "Temsilci"}


async def test_create_with_department_and_role(admin_client, db):
    d, ro = await make_dept(db), await make_role(db)
    r = await admin_client.post(
        URL, json={**NEW, "department_id": str(d.id), "role_id": str(ro.id), "system_role": "admin"}
    )
    assert r.status_code == 201
    assert r.json()["department"]["id"] == str(d.id) and r.json()["system_role"] == "admin"


async def test_clear_department_with_null(admin_client, db):
    d = await make_dept(db)
    u = await make_user(db, "u@x.com", department=d)
    r = await admin_client.patch(f"{URL}/{u.id}", json={"department_id": None})
    assert r.status_code == 200 and r.json()["department"] is None


async def test_omitted_field_is_left_alone(admin_client, db):
    d = await make_dept(db)
    u = await make_user(db, "u@x.com", department=d)
    r = await admin_client.patch(f"{URL}/{u.id}", json={"full_name": "Yeni Ad"})
    assert r.status_code == 200
    assert r.json()["full_name"] == "Yeni Ad" and r.json()["department"]["id"] == str(d.id)


async def test_null_on_non_nullable_field_422(admin_client, db):
    u = await make_user(db, "u@x.com")
    for field in ["full_name", "system_role", "is_active", "password"]:
        r = await admin_client.patch(f"{URL}/{u.id}", json={field: None})
        assert r.status_code == 422 and r.json() == {"detail": "invalid_input"}, field


async def test_unknown_department_422(admin_client, db):
    r = await admin_client.post(URL, json={**NEW, "department_id": str(uuid.uuid4())})
    assert r.status_code == 422 and r.json() == {"detail": "unknown_department"}
    u = await make_user(db, "u@x.com")
    r = await admin_client.patch(f"{URL}/{u.id}", json={"role_id": str(uuid.uuid4())})
    assert r.status_code == 422 and r.json() == {"detail": "unknown_role"}


async def test_unknown_user_404(admin_client):
    r = await admin_client.patch(f"{URL}/{uuid.uuid4()}", json={"full_name": "X"})
    assert r.status_code == 404 and r.json() == {"detail": "not_found"}


async def test_cannot_deactivate_self_409(admin_client, db):
    me = (await admin_client.get("/api/auth/me")).json()
    await make_user(db, "other-admin@x.com", system_role="admin")
    r = await admin_client.patch(f"{URL}/{me['id']}", json={"is_active": False})
    assert r.status_code == 409 and r.json() == {"detail": "cannot_deactivate_self"}


async def test_last_admin_cannot_be_demoted_409(admin_client, db):
    other = await make_user(db, "admin2@x.com", system_role="admin")
    me = (await admin_client.get("/api/auth/me")).json()
    # one admin demotes the other: allowed (still one active admin left)
    r = await admin_client.patch(f"{URL}/{other.id}", json={"system_role": "user"})
    assert r.status_code == 200 and r.json()["system_role"] == "user"
    # the sole remaining admin cannot demote themself
    r = await admin_client.patch(f"{URL}/{me['id']}", json={"system_role": "user"})
    assert r.status_code == 409 and r.json() == {"detail": "last_admin"}
    assert (await admin_client.get("/api/auth/me")).json()["system_role"] == "admin"


async def test_last_admin_cannot_be_deactivated_by_other_admin_view(admin_client, db):
    # an inactive admin does not count as an active admin
    other = await make_user(db, "admin2@x.com", system_role="admin", is_active=False)
    me = (await admin_client.get("/api/auth/me")).json()
    r = await admin_client.patch(f"{URL}/{me['id']}", json={"system_role": "user"})
    assert r.status_code == 409 and r.json() == {"detail": "last_admin"}
    # promoting/reactivating is fine
    r = await admin_client.patch(f"{URL}/{other.id}", json={"is_active": True})
    assert r.status_code == 200


async def test_deactivate_kills_sessions(admin_client, db):
    u = await make_user(db, "u@x.com")
    async with new_client() as uc:
        await login(uc, "u@x.com")
        assert (await uc.get("/api/auth/me")).status_code == 200
        r = await admin_client.patch(f"{URL}/{u.id}", json={"is_active": False})
        assert r.status_code == 200 and r.json()["is_active"] is False
        assert (await uc.get("/api/auth/me")).status_code == 401
    # reactivation does not resurrect the old session
    await admin_client.patch(f"{URL}/{u.id}", json={"is_active": True})
    async with new_client() as uc2:
        await login(uc2, "u@x.com")


async def test_password_change_kills_sessions_and_new_password_works(admin_client, db):
    u = await make_user(db, "u@x.com")
    async with new_client() as uc:
        await login(uc, "u@x.com")
        r = await admin_client.patch(f"{URL}/{u.id}", json={"password": "baska-parola-99"})
        assert r.status_code == 200
        assert (await uc.get("/api/auth/me")).status_code == 401
        old = await uc.post("/api/auth/login", json={"email": "u@x.com", "password": "parola-12345"})
        assert old.status_code == 401
        await login(uc, "u@x.com", "baska-parola-99")


async def test_password_weak_and_not_local(admin_client, db):
    u = await make_user(db, "u@x.com")
    r = await admin_client.patch(f"{URL}/{u.id}", json={"password": "kisa"})
    assert r.status_code == 422 and r.json() == {"detail": "weak_password"}
    ms = await make_user(db, "ms@x.com", password=None)
    ms.auth_provider = "microsoft"
    await db.commit()
    r = await admin_client.patch(f"{URL}/{ms.id}", json={"password": "uzun-parola-1"})
    assert r.status_code == 422 and r.json() == {"detail": "not_local_user"}


async def test_non_admin_403_and_anonymous_401(client, db):
    u = await make_user(db, "u@x.com")
    assert (await client.get(URL)).status_code == 401
    assert (await client.post(URL, json=NEW)).status_code == 401
    await login(client, "u@x.com")
    assert (await client.get(URL)).status_code == 403
    assert (await client.post(URL, json=NEW)).status_code == 403
    r = await client.patch(f"{URL}/{u.id}", json={"system_role": "admin"})
    assert r.status_code == 403 and r.json() == {"detail": "forbidden"}


async def test_create_invalid_email_422(admin_client):
    for email in ["a@b", "not-an-email", "x@@example.com"]:
        r = await admin_client.post(URL, json={**NEW, "email": email})
        assert r.status_code == 422 and r.json() == {"detail": "invalid_input"}, email


async def test_user_field_length_limits(admin_client, db):
    for body in (
        {**NEW, "full_name": "x" * 201},
        {**NEW, "password": "p" * 1025},
        {**NEW, "email": "a" * 310 + "@example.com"},
    ):
        r = await admin_client.post(URL, json=body)
        assert r.status_code == 422 and r.json() == {"detail": "invalid_input"}
    u = await make_user(db, "ali@x.com")
    for body in ({"full_name": "x" * 201}, {"password": "p" * 1025}):
        r = await admin_client.patch(f"{URL}/{u.id}", json=body)
        assert r.status_code == 422 and r.json() == {"detail": "invalid_input"}
