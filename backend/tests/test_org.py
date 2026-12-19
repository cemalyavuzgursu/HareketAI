import uuid

import pytest

from app.models import Department, Role
from tests.conftest import login, make_user

PREFIXES = ["departments", "roles"]
MODELS = {"departments": Department, "roles": Role}


def url(prefix: str, suffix: str = "") -> str:
    return f"/api/admin/{prefix}{suffix}"


@pytest.mark.parametrize("prefix", PREFIXES)
async def test_create_and_list(admin_client, prefix):
    r = await admin_client.post(url(prefix), json={"name": "  Satış  "})
    assert r.status_code == 201
    body = r.json()
    assert body["name"] == "Satış" and body["user_count"] == 0 and body["id"]
    await admin_client.post(url(prefix), json={"name": "Muhasebe"})
    r = await admin_client.get(url(prefix))
    assert r.status_code == 200
    assert [i["name"] for i in r.json()] == ["Muhasebe", "Satış"]


@pytest.mark.parametrize("prefix", PREFIXES)
async def test_empty_name_422(admin_client, prefix):
    for name in ["", "   "]:
        r = await admin_client.post(url(prefix), json={"name": name})
        assert r.status_code == 422
        assert r.json() == {"detail": "invalid_input"}


@pytest.mark.parametrize("prefix", PREFIXES)
async def test_duplicate_name_case_insensitive_409(admin_client, prefix):
    assert (await admin_client.post(url(prefix), json={"name": "Satış"})).status_code == 201
    r = await admin_client.post(url(prefix), json={"name": "SATIŞ"})
    assert r.status_code == 409
    assert r.json() == {"detail": "name_taken"}


@pytest.mark.parametrize("prefix", PREFIXES)
async def test_rename(admin_client, prefix):
    created = (await admin_client.post(url(prefix), json={"name": "Satış"})).json()
    r = await admin_client.patch(url(prefix, f"/{created['id']}"), json={"name": "Pazarlama"})
    assert r.status_code == 200
    assert r.json()["name"] == "Pazarlama" and r.json()["id"] == created["id"]
    # renaming to a case variant of itself is allowed
    r = await admin_client.patch(url(prefix, f"/{created['id']}"), json={"name": "PAZARLAMA"})
    assert r.status_code == 200


@pytest.mark.parametrize("prefix", PREFIXES)
async def test_rename_conflict_409(admin_client, prefix):
    await admin_client.post(url(prefix), json={"name": "Satış"})
    other = (await admin_client.post(url(prefix), json={"name": "Muhasebe"})).json()
    r = await admin_client.patch(url(prefix, f"/{other['id']}"), json={"name": "satış"})
    assert r.status_code == 409
    assert r.json() == {"detail": "name_taken"}


@pytest.mark.parametrize("prefix", PREFIXES)
async def test_rename_missing_404(admin_client, prefix):
    r = await admin_client.patch(url(prefix, f"/{uuid.uuid4()}"), json={"name": "X"})
    assert r.status_code == 404


@pytest.mark.parametrize("prefix", PREFIXES)
async def test_delete_unused_204(admin_client, prefix):
    created = (await admin_client.post(url(prefix), json={"name": "Satış"})).json()
    r = await admin_client.delete(url(prefix, f"/{created['id']}"))
    assert r.status_code == 204
    assert (await admin_client.get(url(prefix))).json() == []
    assert (await admin_client.delete(url(prefix, f"/{created['id']}"))).status_code == 404


@pytest.mark.parametrize("prefix", PREFIXES)
async def test_delete_in_use_409(admin_client, db, prefix):
    created = (await admin_client.post(url(prefix), json={"name": "Satış"})).json()
    item = await db.get(MODELS[prefix], uuid.UUID(created["id"]))
    kw = {"department": item} if prefix == "departments" else {"role": item}
    await make_user(db, "ali@x.com", **kw)
    r = await admin_client.delete(url(prefix, f"/{created['id']}"))
    assert r.status_code == 409
    assert r.json() == {"detail": "in_use"}
    listed = (await admin_client.get(url(prefix))).json()
    assert listed[0]["user_count"] == 1


@pytest.mark.parametrize("prefix", PREFIXES)
async def test_non_admin_403(client, db, prefix):
    await make_user(db, "user@x.com")
    await login(client, "user@x.com")
    r = await client.get(url(prefix))
    assert r.status_code == 403 and r.json() == {"detail": "forbidden"}
    r = await client.post(url(prefix), json={"name": "X"})
    assert r.status_code == 403


@pytest.mark.parametrize("prefix", PREFIXES)
async def test_anonymous_401(client, prefix):
    r = await client.get(url(prefix))
    assert r.status_code == 401


@pytest.mark.parametrize("prefix", PREFIXES)
async def test_name_over_200_chars_422(admin_client, prefix):
    r = await admin_client.post(url(prefix), json={"name": "x" * 201})
    assert r.status_code == 422 and r.json() == {"detail": "invalid_input"}
