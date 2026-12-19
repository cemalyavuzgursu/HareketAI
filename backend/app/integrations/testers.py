from dataclasses import dataclass
from urllib.parse import quote

import httpx

TIMEOUT = 10
NO_CONNECTION = "Bağlantı kurulamadı"
INVALID_CHARS = "Değerlerde geçersiz karakter var"


@dataclass
class TestResult:
    __test__ = False  # not a pytest class

    ok: bool
    message: str


def _unexpected(status: int) -> TestResult:
    return TestResult(False, f"Beklenmeyen yanıt (HTTP {status})")


async def test_anthropic(values: dict[str, str]) -> TestResult:
    url = f"https://api.anthropic.com/v1/models/{quote(values['model'], safe='')}"
    headers = {"x-api-key": values["api_key"], "anthropic-version": "2023-06-01"}
    try:
        async with httpx.AsyncClient(timeout=TIMEOUT) as client:
            r = await client.get(url, headers=headers)
    except httpx.HTTPError:
        return TestResult(False, NO_CONNECTION)
    except UnicodeError:  # value not encodable into a header/URL
        return TestResult(False, INVALID_CHARS)
    if r.status_code == 200:
        return TestResult(True, "Bağlantı başarılı")
    if r.status_code == 401:
        return TestResult(False, "API anahtarı geçersiz")
    if r.status_code == 404:
        return TestResult(False, "Model bulunamadı")
    return _unexpected(r.status_code)


async def test_microsoft(values: dict[str, str]) -> TestResult:
    token_url = (
        f"https://login.microsoftonline.com/{quote(values['tenant_id'], safe='')}/oauth2/v2.0/token"
    )
    form = {
        "grant_type": "client_credentials",
        "client_id": values["client_id"],
        "client_secret": values["client_secret"],
        "scope": "https://graph.microsoft.com/.default",
    }
    try:
        async with httpx.AsyncClient(timeout=TIMEOUT) as client:
            tr = await client.post(token_url, data=form)
            if tr.status_code != 200:
                return TestResult(False, "Tenant/Client bilgileri veya secret hatalı")
            try:
                access_token = tr.json()["access_token"]
            except (ValueError, KeyError, TypeError):
                return TestResult(False, "Tenant/Client bilgileri veya secret hatalı")
            r = await client.get(
                "https://graph.microsoft.com/v1.0/organization",
                headers={"Authorization": f"Bearer {access_token}"},
            )
    except httpx.HTTPError:
        return TestResult(False, NO_CONNECTION)
    except UnicodeError:  # value not encodable into a header/URL
        return TestResult(False, INVALID_CHARS)
    if r.status_code == 200:
        return TestResult(True, "Bağlantı başarılı")
    if r.status_code == 403:
        return TestResult(False, "Uygulamaya yönetici onayı (admin consent) verilmemiş")
    return _unexpected(r.status_code)


TESTERS = {"anthropic": test_anthropic, "microsoft": test_microsoft}
