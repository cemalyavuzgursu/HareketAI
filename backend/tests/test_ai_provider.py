import httpx
import pytest
import respx
from sqlalchemy import select

from app.integrations.service import get_ai_provider
from app.models import IntegrationSetting
from tests.conftest import login, make_user

URL = "/api/admin/integrations"
GEMINI = "https://generativelanguage.googleapis.com/v1beta/models"
KEY = "AIzaSyTestKey0123456789"


def _view(views, key):
    return next(v for v in views if v["key"] == key)


def _field(view, name):
    return next(f for f in view["fields"] if f["name"] == name)


async def test_provider_view_defaults(admin_client):
    views = (await admin_client.get(URL)).json()
    ai = _view(views, "ai")
    assert ai["configured"] is True
    assert ai["testable"] is False
    provider = _field(ai, "provider")
    assert provider["value"] == "anthropic"
    assert provider["options"] == ["anthropic", "gemini"]
    assert provider["option_labels"] == {
        "anthropic": "Claude (Anthropic)",
        "gemini": "Google Gemini",
    }
    gemini = _view(views, "gemini")
    assert gemini["testable"] is True
    assert gemini["configured"] is False
    assert _field(gemini, "model")["value"] == "gemini-helium"
    assert _field(gemini, "model")["options"] == [
        "gemini-helium",
        "gemini-4-neon",
        "gemini-4-carbon",
    ]
    assert _field(gemini, "model")["option_labels"] is None


async def test_get_ai_provider_default_and_saved(admin_client, db):
    assert await get_ai_provider(db) == "anthropic"
    await admin_client.put(f"{URL}/gemini", json={"values": {"api_key": KEY}})
    r = await admin_client.put(f"{URL}/ai", json={"values": {"provider": "gemini"}})
    assert r.status_code == 200
    assert _field(r.json(), "provider")["value"] == "gemini"
    assert await get_ai_provider(db) == "gemini"


async def test_unknown_provider_rejected(admin_client):
    r = await admin_client.put(f"{URL}/ai", json={"values": {"provider": "openai"}})
    assert r.status_code == 422
    assert r.json() == {"detail": "invalid_value"}


async def test_provider_has_no_connection_test(admin_client):
    r = await admin_client.post(f"{URL}/ai/test", json={"values": {}})
    assert r.status_code == 404
    assert r.json() == {"detail": "not_found"}


async def test_gemini_key_is_stored_masked(admin_client):
    r = await admin_client.put(f"{URL}/gemini", json={"values": {"api_key": KEY}})
    assert r.status_code == 200
    assert KEY not in r.text
    assert _field(r.json(), "api_key")["masked"] == "••••6789"
    assert r.json()["configured"] is True


@respx.mock
async def test_gemini_test_ok(admin_client):
    route = respx.get(f"{GEMINI}/gemini-helium").mock(return_value=httpx.Response(200, json={}))
    r = await admin_client.post(f"{URL}/gemini/test", json={"values": {"api_key": KEY}})
    assert r.json() == {"ok": True, "message": "Bağlantı başarılı"}
    assert route.calls.last.request.headers["x-goog-api-key"] == KEY
    assert KEY not in str(route.calls.last.request.url)


@pytest.mark.parametrize(
    ("response", "message"),
    [
        (httpx.Response(401), "API anahtarı geçersiz"),
        (
            httpx.Response(
                400,
                json={
                    "error": {
                        "status": "INVALID_ARGUMENT",
                        "details": [{"reason": "API_KEY_INVALID"}],
                    }
                },
            ),
            "API anahtarı geçersiz",
        ),
        (httpx.Response(403), "Bu anahtarın Gemini API erişim izni yok"),
        (httpx.Response(404), "Model bulunamadı"),
        (httpx.Response(400, json={"error": {"status": "FAILED_PRECONDITION"}}), "Beklenmeyen yanıt (HTTP 400)"),
        (httpx.Response(400, text="not json"), "Beklenmeyen yanıt (HTTP 400)"),
    ],
)
@respx.mock
async def test_gemini_test_errors(admin_client, response, message):
    respx.get(f"{GEMINI}/gemini-helium").mock(return_value=response)
    r = await admin_client.post(f"{URL}/gemini/test", json={"values": {"api_key": KEY}})
    assert r.json() == {"ok": False, "message": message}


@respx.mock
async def test_gemini_test_network_error(admin_client):
    respx.get(f"{GEMINI}/gemini-4-neon").mock(side_effect=httpx.ConnectTimeout("boom"))
    r = await admin_client.post(
        f"{URL}/gemini/test", json={"values": {"api_key": KEY, "model": "gemini-4-neon"}}
    )
    assert r.json() == {"ok": False, "message": "Bağlantı kurulamadı"}


async def test_cannot_activate_provider_without_key(admin_client, db):
    r = await admin_client.put(f"{URL}/ai", json={"values": {"provider": "gemini"}})
    assert r.status_code == 422
    assert r.json() == {"detail": "provider_not_configured"}
    assert await get_ai_provider(db) == "anthropic"


async def test_stale_stored_provider_falls_back_to_default(admin_client, db):
    db.add(IntegrationSetting(key="ai", values={"provider": "openai"}, secrets={}))
    await db.commit()
    assert await get_ai_provider(db) == "anthropic"
    views = (await admin_client.get(URL)).json()
    assert _field(_view(views, "ai"), "provider")["value"] == "anthropic"


async def test_gemini_key_is_encrypted_in_db(admin_client, db):
    await admin_client.put(f"{URL}/gemini", json={"values": {"api_key": KEY}})
    row = (
        await db.execute(select(IntegrationSetting).where(IntegrationSetting.key == "gemini"))
    ).scalar_one()
    assert KEY not in str(row.secrets)
    assert KEY not in str(row.values)


async def test_non_admin_cannot_change_provider(client, db):
    await make_user(db, "u@example.com")
    await login(client, "u@example.com")
    r = await client.put(f"{URL}/ai", json={"values": {"provider": "gemini"}})
    assert r.status_code == 403
