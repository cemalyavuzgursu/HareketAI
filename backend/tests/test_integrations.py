import httpx
import pytest
import respx
from sqlalchemy import select

from app.integrations.service import IntegrationUnavailable, get_integration_values
from app.models import IntegrationSetting
from tests.conftest import login, make_user

SECRET = "sk-ant-api03-XYZa3F9"
MODELS = "https://api.anthropic.com/v1/models"
MS_TOKEN = "https://login.microsoftonline.com/tenant-1/oauth2/v2.0/token"
MS_ORG = "https://graph.microsoft.com/v1.0/organization"
URL = "/api/admin/integrations"


def _by_key(views, key):
    return next(v for v in views if v["key"] == key)


def _field(view, name):
    return next(f for f in view["fields"] if f["name"] == name)


async def test_list_unconfigured(admin_client):
    r = await admin_client.get(URL)
    assert r.status_code == 200
    views = r.json()
    assert [v["key"] for v in views] == ["ai", "anthropic", "gemini", "microsoft"]
    assert all(v["configured"] is False for v in views[1:])
    assert _field(views[1], "model")["value"] == "claude-sonnet-5-5"
    assert _field(views[1], "model")["options"] == [
        "claude-opus-5-5",
        "claude-sonnet-5-5",
        "claude-haiku-5-5",
    ]


async def test_save_and_view_masks_secret(admin_client, db):
    r = await admin_client.put(f"{URL}/anthropic", json={"values": {"api_key": SECRET}})
    assert r.status_code == 200
    assert SECRET not in r.text
    assert r.json()["configured"] is True
    r = await admin_client.get(URL)
    assert SECRET not in r.text
    f = _field(_by_key(r.json(), "anthropic"), "api_key")
    assert f["masked"] == "••••a3F9"
    assert f["value"] is None
    row = (await db.execute(select(IntegrationSetting))).scalar_one()
    assert SECRET not in str(row.secrets)
    assert SECRET not in str(row.values)
    assert row.updated_by is not None


async def test_empty_secret_keeps_existing(admin_client, db):
    await admin_client.put(f"{URL}/anthropic", json={"values": {"api_key": SECRET}})
    before = (await db.execute(select(IntegrationSetting))).scalar_one().secrets["api_key"]
    r = await admin_client.put(
        f"{URL}/anthropic", json={"values": {"api_key": "", "model": "claude-opus-5-5"}}
    )
    assert r.status_code == 200
    v = r.json()
    assert _field(v, "api_key")["masked"] == "••••a3F9"
    assert _field(v, "model")["value"] == "claude-opus-5-5"
    await db.rollback()
    after = (await db.execute(select(IntegrationSetting))).scalar_one().secrets["api_key"]
    assert after == before
    # missing field also keeps it
    await admin_client.put(f"{URL}/anthropic", json={"values": {"model": "claude-haiku-5-5"}})
    vals = await get_integration_values(db, "anthropic")
    assert vals == {"api_key": SECRET, "model": "claude-haiku-5-5"}


async def test_get_values_returns_default_for_unset(admin_client, db):
    await admin_client.put(f"{URL}/anthropic", json={"values": {"api_key": SECRET}})
    vals = await get_integration_values(db, "anthropic")
    assert vals["model"] == "claude-sonnet-5-5"
    r = await admin_client.get(URL)
    assert _by_key(r.json(), "anthropic")["configured"] is True


async def test_unknown_field_422(admin_client):
    r = await admin_client.put(f"{URL}/anthropic", json={"values": {"bogus": "x"}})
    assert r.status_code == 422
    assert r.json() == {"detail": "unknown_field"}


async def test_unknown_integration_404(admin_client):
    r = await admin_client.put(f"{URL}/nope", json={"values": {}})
    assert r.status_code == 404
    assert r.json() == {"detail": "not_found"}
    r = await admin_client.post(f"{URL}/nope/test", json={"values": {}})
    assert r.status_code == 404


async def test_invalid_body_422(admin_client):
    r = await admin_client.put(f"{URL}/anthropic", json={"values": {"api_key": 5}})
    assert r.status_code == 422
    assert r.json() == {"detail": "invalid_input"}


async def test_master_key_lost_reports_secret_unreadable(admin_client, db, tmp_path):
    await admin_client.put(f"{URL}/anthropic", json={"values": {"api_key": SECRET}})
    (tmp_path / "master.key").unlink()
    r = await admin_client.get(URL)
    assert r.status_code == 200
    v = _by_key(r.json(), "anthropic")
    assert v["error"] == "secret_unreadable"
    assert v["configured"] is False
    assert _field(v, "api_key")["masked"] is None
    assert SECRET not in r.text
    with pytest.raises(IntegrationUnavailable):
        await get_integration_values(db, "anthropic")
    r = await admin_client.put(f"{URL}/anthropic", json={"values": {"api_key": "sk-new-key-0000"}})
    assert r.status_code == 200
    assert r.json()["configured"] is True
    assert r.json()["error"] is None


async def test_non_admin_403(client, db):
    await make_user(db, "u@x.com")
    await login(client, "u@x.com")
    assert (await client.get(URL)).status_code == 403
    assert (await client.put(f"{URL}/anthropic", json={"values": {}})).status_code == 403
    assert (await client.post(f"{URL}/anthropic/test", json={"values": {}})).status_code == 403


@respx.mock
async def test_anthropic_test_ok(admin_client):
    route = respx.get(f"{MODELS}/claude-sonnet-5-5").mock(return_value=httpx.Response(200, json={}))
    r = await admin_client.post(f"{URL}/anthropic/test", json={"values": {"api_key": SECRET}})
    assert r.json()["ok"] is True
    req = route.calls.last.request
    assert req.headers["x-api-key"] == SECRET
    assert req.headers["anthropic-version"] == "2023-06-01"
    assert SECRET not in r.text


@respx.mock
async def test_anthropic_test_bad_key(admin_client):
    respx.get(f"{MODELS}/claude-sonnet-5-5").mock(return_value=httpx.Response(401))
    r = await admin_client.post(f"{URL}/anthropic/test", json={"values": {"api_key": SECRET}})
    assert r.json() == {"ok": False, "message": "API anahtarı geçersiz"}


@respx.mock
async def test_anthropic_test_model_not_found(admin_client):
    respx.get(f"{MODELS}/claude-sonnet-5-5").mock(return_value=httpx.Response(404))
    r = await admin_client.post(f"{URL}/anthropic/test", json={"values": {"api_key": SECRET}})
    assert r.json() == {"ok": False, "message": "Model bulunamadı"}


@respx.mock
async def test_anthropic_test_network_error(admin_client):
    respx.get(f"{MODELS}/claude-sonnet-5-5").mock(side_effect=httpx.ConnectTimeout("boom"))
    r = await admin_client.post(f"{URL}/anthropic/test", json={"values": {"api_key": SECRET}})
    assert r.json() == {"ok": False, "message": "Bağlantı kurulamadı"}


@respx.mock
async def test_test_uses_unsaved_values_over_saved(admin_client):
    await admin_client.put(
        f"{URL}/anthropic", json={"values": {"api_key": SECRET, "model": "claude-opus-5-5"}}
    )
    haiku = respx.get(f"{MODELS}/claude-haiku-5-5").mock(return_value=httpx.Response(200))
    r = await admin_client.post(f"{URL}/anthropic/test", json={"values": {"model": "claude-haiku-5-5"}})
    assert r.json()["ok"] is True
    assert haiku.called
    assert haiku.calls.last.request.headers["x-api-key"] == SECRET  # saved secret reused


@respx.mock
async def test_microsoft_test_ok(admin_client):
    tok = respx.post(MS_TOKEN).mock(return_value=httpx.Response(200, json={"access_token": "AT"}))
    org = respx.get(MS_ORG).mock(return_value=httpx.Response(200, json={"value": []}))
    r = await admin_client.post(
        f"{URL}/microsoft/test",
        json={"values": {"tenant_id": "tenant-1", "client_id": "cid", "client_secret": "csecret"}},
    )
    assert r.json()["ok"] is True
    body = tok.calls.last.request.content.decode()
    assert "grant_type=client_credentials" in body
    assert "graph.microsoft.com" in body
    assert org.calls.last.request.headers["authorization"] == "Bearer AT"
    assert "csecret" not in r.text


@respx.mock
async def test_microsoft_test_bad_token(admin_client):
    respx.post(MS_TOKEN).mock(return_value=httpx.Response(401, json={"error": "invalid_client"}))
    r = await admin_client.post(
        f"{URL}/microsoft/test",
        json={"values": {"tenant_id": "tenant-1", "client_id": "cid", "client_secret": "csecret"}},
    )
    assert r.json() == {"ok": False, "message": "Tenant/Client bilgileri veya secret hatalı"}


@respx.mock
async def test_microsoft_test_no_consent(admin_client):
    respx.post(MS_TOKEN).mock(return_value=httpx.Response(200, json={"access_token": "AT"}))
    respx.get(MS_ORG).mock(return_value=httpx.Response(403))
    r = await admin_client.post(
        f"{URL}/microsoft/test",
        json={"values": {"tenant_id": "tenant-1", "client_id": "cid", "client_secret": "csecret"}},
    )
    assert r.json() == {
        "ok": False,
        "message": "Uygulamaya yönetici onayı (admin consent) verilmemiş",
    }


async def test_missing_required_field_message(admin_client):
    r = await admin_client.post(f"{URL}/anthropic/test", json={"values": {}})
    assert r.json() == {"ok": False, "message": "Eksik alan: API anahtarı"}
    r = await admin_client.post(f"{URL}/microsoft/test", json={"values": {"tenant_id": "t"}})
    assert r.json() == {"ok": False, "message": "Eksik alan: Client ID"}


# --- value hygiene (trim, invalid chars, options) ---


async def test_values_are_trimmed_on_save(admin_client, db):
    r = await admin_client.put(
        f"{URL}/microsoft",
        json={"values": {"tenant_id": "  tenant-1 ", "client_id": "cid\t", "client_secret": f"{SECRET}  "}},
    )
    assert r.status_code == 200
    assert _field(r.json(), "tenant_id")["value"] == "tenant-1"
    vals = await get_integration_values(db, "microsoft")
    assert vals == {"tenant_id": "tenant-1", "client_id": "cid", "client_secret": SECRET}


async def test_whitespace_only_secret_keeps_stored(admin_client, db):
    await admin_client.put(f"{URL}/anthropic", json={"values": {"api_key": SECRET}})
    r = await admin_client.put(f"{URL}/anthropic", json={"values": {"api_key": "   "}})
    assert r.status_code == 200
    assert _field(r.json(), "api_key")["masked"] == "••••a3F9"
    await db.rollback()
    assert (await get_integration_values(db, "anthropic"))["api_key"] == SECRET


@pytest.mark.parametrize("bad", ["sk-ant\u200bxyz123", "sk-ant-ğüş12345", "sk-ant\x07xyz123"])
async def test_invalid_secret_chars_422_on_save(admin_client, db, bad):
    r = await admin_client.put(f"{URL}/anthropic", json={"values": {"api_key": bad}})
    assert r.status_code == 422
    assert r.json() == {"detail": "invalid_value"}
    assert (await db.execute(select(IntegrationSetting))).scalars().all() == []


@respx.mock
async def test_invalid_secret_chars_422_on_test(admin_client):
    route = respx.get(f"{MODELS}/claude-sonnet-5-5").mock(return_value=httpx.Response(200))
    r = await admin_client.post(
        f"{URL}/anthropic/test", json={"values": {"api_key": "sk-ant\u200bxyz123"}}
    )
    assert r.status_code == 422
    assert r.json() == {"detail": "invalid_value"}
    assert not route.called


@respx.mock
async def test_test_trims_values(admin_client):
    route = respx.get(f"{MODELS}/claude-haiku-5-5").mock(return_value=httpx.Response(200))
    r = await admin_client.post(
        f"{URL}/anthropic/test",
        json={"values": {"api_key": f"  {SECRET} ", "model": " claude-haiku-5-5 "}},
    )
    assert r.json()["ok"] is True
    assert route.calls.last.request.headers["x-api-key"] == SECRET


@respx.mock
async def test_whitespace_only_secret_on_test_uses_saved(admin_client):
    await admin_client.put(f"{URL}/anthropic", json={"values": {"api_key": SECRET}})
    route = respx.get(f"{MODELS}/claude-sonnet-5-5").mock(return_value=httpx.Response(200))
    r = await admin_client.post(f"{URL}/anthropic/test", json={"values": {"api_key": "   "}})
    assert r.json()["ok"] is True
    assert route.calls.last.request.headers["x-api-key"] == SECRET


async def test_option_value_must_be_listed(admin_client):
    r = await admin_client.put(
        f"{URL}/anthropic", json={"values": {"api_key": SECRET, "model": "gpt-4"}}
    )
    assert r.status_code == 422
    assert r.json() == {"detail": "invalid_value"}
    r = await admin_client.post(
        f"{URL}/anthropic/test", json={"values": {"api_key": SECRET, "model": "gpt-4"}}
    )
    assert r.status_code == 422
    assert r.json() == {"detail": "invalid_value"}


async def test_value_over_4096_chars_422(admin_client):
    r = await admin_client.put(f"{URL}/anthropic", json={"values": {"api_key": "a" * 4097}})
    assert r.status_code == 422
    assert r.json() == {"detail": "invalid_input"}


@respx.mock
async def test_tester_survives_unencodable_header():
    from app.integrations.testers import test_anthropic

    respx.get(f"{MODELS}/claude-sonnet-5-5").mock(return_value=httpx.Response(200))
    result = await test_anthropic({"api_key": "sk-ğ\u200b", "model": "claude-sonnet-5-5"})
    assert result.ok is False


# --- unreadable / broken master key ---


async def test_test_with_unreadable_saved_secret_says_reenter(admin_client, tmp_path):
    await admin_client.put(f"{URL}/anthropic", json={"values": {"api_key": SECRET}})
    (tmp_path / "master.key").unlink()
    r = await admin_client.post(f"{URL}/anthropic/test", json={"values": {}})
    assert r.status_code == 200
    assert r.json() == {"ok": False, "message": "Kayıtlı anahtar okunamadı, lütfen yeniden girin."}


async def test_wrong_size_master_key_on_save(admin_client, tmp_path):
    (tmp_path / "master.key").write_bytes(b"short")
    r = await admin_client.put(f"{URL}/anthropic", json={"values": {"api_key": SECRET}})
    assert r.status_code == 500
    assert r.json() == {"detail": "master_key_invalid"}


async def test_wrong_size_master_key_on_view(admin_client, tmp_path):
    await admin_client.put(f"{URL}/anthropic", json={"values": {"api_key": SECRET}})
    (tmp_path / "master.key").write_bytes(b"short")
    r = await admin_client.get(URL)
    assert r.status_code == 200
    assert _by_key(r.json(), "anthropic")["error"] == "secret_unreadable"


async def test_unreadable_master_key_file_on_view(admin_client, tmp_path):
    await admin_client.put(f"{URL}/anthropic", json={"values": {"api_key": SECRET}})
    key = tmp_path / "master.key"
    key.unlink()
    key.mkdir()  # reading it now raises OSError (IsADirectoryError)
    r = await admin_client.get(URL)
    assert r.status_code == 200
    assert _by_key(r.json(), "anthropic")["error"] == "secret_unreadable"
    r = await admin_client.put(f"{URL}/anthropic", json={"values": {"api_key": SECRET}})
    assert r.status_code == 500
    assert r.json() == {"detail": "master_key_invalid"}
