import asyncio
from datetime import datetime, timedelta, timezone

import httpx
from sqlalchemy import select, update

from app.auth.router import client_key
from app.main import app
from app.models import LoginAttempt, Session, User
from tests.conftest import login, make_user

PW = "parola-12345"


async def test_login_success_sets_cookie_and_me_works(client, db):
    await make_user(db, "ali@x.com")
    r = await client.post("/api/auth/login", json={"email": "ali@x.com", "password": PW})
    assert r.status_code == 200
    body = r.json()
    assert body["email"] == "ali@x.com"
    assert body["system_role"] == "user"
    assert body["auth_provider"] == "local"
    assert body["department"] is None and body["role"] is None
    set_cookie = r.headers["set-cookie"].lower()
    assert "hai_session=" in set_cookie
    assert "httponly" in set_cookie
    assert "samesite=lax" in set_cookie
    assert "max-age=604800" in set_cookie
    me = await client.get("/api/auth/me")
    assert me.status_code == 200
    assert me.json()["id"] == body["id"]
    user = (await db.execute(select(User).where(User.email == "ali@x.com"))).scalar_one()
    await db.refresh(user)
    assert user.last_login_at is not None
    # raw token is never stored: only its sha256 hex
    raw = client.cookies.get("hai_session")
    stored = (await db.execute(select(Session))).scalars().all()
    assert len(stored) == 1 and stored[0].token_hash != raw and len(stored[0].token_hash) == 64


async def test_me_without_cookie_401(client):
    r = await client.get("/api/auth/me")
    assert r.status_code == 401
    assert r.json() == {"detail": "not_authenticated"}


async def test_login_wrong_password_401(client, db):
    await make_user(db, "ali@x.com")
    r = await client.post("/api/auth/login", json={"email": "ali@x.com", "password": "yanlis"})
    assert r.status_code == 401
    assert r.json() == {"detail": "invalid_credentials"}


async def test_login_inactive_user_401_same_message(client, db):
    await make_user(db, "ali@x.com", is_active=False)
    bad = await client.post("/api/auth/login", json={"email": "ali@x.com", "password": PW})
    unknown = await client.post("/api/auth/login", json={"email": "yok@x.com", "password": PW})
    assert bad.status_code == unknown.status_code == 401
    assert bad.json() == unknown.json() == {"detail": "invalid_credentials"}


async def test_login_passwordless_user_401_same_message(client, db):
    await make_user(db, "ms@x.com", password=None)
    r = await client.post("/api/auth/login", json={"email": "ms@x.com", "password": PW})
    assert r.status_code == 401
    assert r.json() == {"detail": "invalid_credentials"}


async def test_login_email_case_insensitive(client, db):
    await make_user(db, "ALI@x.com")
    r = await client.post("/api/auth/login", json={"email": "ali@x.com", "password": PW})
    assert r.status_code == 200
    r2 = await client.post("/api/auth/login", json={"email": "  Ali@X.com ", "password": PW})
    assert r2.status_code == 200


async def test_rate_limit_after_5_failures(client, db):
    await make_user(db, "ali@x.com")
    for _ in range(5):
        r = await client.post("/api/auth/login", json={"email": "ali@x.com", "password": "yanlis"})
        assert r.status_code == 401
    r = await client.post("/api/auth/login", json={"email": "ali@x.com", "password": PW})
    assert r.status_code == 429
    assert r.json() == {"detail": "too_many_attempts"}
    attempts = (await db.execute(select(LoginAttempt))).scalars().all()
    assert len(attempts) == 5 and all(a.email == "ali@x.com" and not a.success for a in attempts)


async def test_rate_limit_applies_to_unknown_email_and_ignores_old_attempts(client, db):
    for _ in range(5):
        await client.post("/api/auth/login", json={"email": "yok@x.com", "password": "x"})
    r = await client.post("/api/auth/login", json={"email": "YOK@x.com", "password": "x"})
    assert r.status_code == 429
    await db.execute(
        update(LoginAttempt).values(at=datetime.now(timezone.utc) - timedelta(minutes=16))
    )
    await db.commit()
    r = await client.post("/api/auth/login", json={"email": "yok@x.com", "password": "x"})
    assert r.status_code == 401


async def test_successful_login_recorded(client, db):
    await make_user(db, "ali@x.com")
    await login(client, "ali@x.com")
    attempts = (await db.execute(select(LoginAttempt))).scalars().all()
    assert len(attempts) == 1 and attempts[0].success is True


async def test_logout_invalidates_session(client, db):
    await make_user(db, "ali@x.com")
    await login(client, "ali@x.com")
    raw = client.cookies.get("hai_session")
    r = await client.post("/api/auth/logout")
    assert r.status_code == 204
    assert (await db.execute(select(Session))).scalars().all() == []
    # replaying the old cookie must fail too
    client.cookies.set("hai_session", raw)
    assert (await client.get("/api/auth/me")).status_code == 401


async def test_deactivated_user_existing_session_401(client, db):
    user = await make_user(db, "ali@x.com")
    await login(client, "ali@x.com")
    await db.execute(update(User).where(User.id == user.id).values(is_active=False))
    await db.commit()
    r = await client.get("/api/auth/me")
    assert r.status_code == 401
    assert r.json() == {"detail": "not_authenticated"}


async def test_expired_session_401(client, db):
    await make_user(db, "ali@x.com")
    await login(client, "ali@x.com")
    await db.execute(update(Session).values(expires_at=datetime.now(timezone.utc) - timedelta(seconds=1)))
    await db.commit()
    assert (await client.get("/api/auth/me")).status_code == 401


async def test_garbage_cookie_401(client):
    client.cookies.set("hai_session", "not-a-real-token")
    assert (await client.get("/api/auth/me")).status_code == 401


async def test_mutation_without_csrf_header_403():
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as c:
        r = await c.post("/api/auth/logout")
        assert r.status_code == 403
        assert r.json() == {"detail": "csrf"}
        r = await c.post("/api/auth/login", json={"email": "a@x.com", "password": "x"})
        assert r.status_code == 403
        # safe methods are never blocked
        assert (await c.get("/api/health")).status_code == 200
        assert (await c.options("/api/auth/me")).status_code != 403


async def test_admin_client_is_isolated_from_client(client, admin_client):
    assert (await admin_client.get("/api/auth/me")).json()["system_role"] == "admin"
    assert (await client.get("/api/auth/me")).status_code == 401


async def _client_from(ip):
    return httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app, client=(ip, 123)),
        base_url="http://test",
        headers={"X-Requested-With": "hareket-ai"},
    )


async def test_lockout_is_per_ip_not_per_email(db):
    await make_user(db, "ali@x.com")
    attacker = await _client_from("1.2.3.4")
    victim = await _client_from("5.6.7.8")
    async with attacker, victim:
        for _ in range(5):
            r = await attacker.post("/api/auth/login", json={"email": "ali@x.com", "password": "x"})
            assert r.status_code == 401
        r = await attacker.post("/api/auth/login", json={"email": "ali@x.com", "password": PW})
        assert r.status_code == 429
        r = await victim.post("/api/auth/login", json={"email": "ali@x.com", "password": PW})
        assert r.status_code == 200
    ips = {a.ip for a in (await db.execute(select(LoginAttempt))).scalars()}
    assert ips == {"1.2.3.4", "5.6.7.8"}


async def test_concurrent_burst_cannot_exceed_5_guesses(db):
    await make_user(db, "ali@x.com")
    c = await _client_from("1.2.3.4")
    async with c:
        results = await asyncio.gather(
            *[
                c.post("/api/auth/login", json={"email": "ali@x.com", "password": "x"})
                for _ in range(10)
            ]
        )
    codes = sorted(r.status_code for r in results)
    assert codes == [401] * 5 + [429] * 5
    failures = (
        await db.execute(select(LoginAttempt).where(LoginAttempt.success.is_(False)))
    ).scalars().all()
    assert len(failures) == 5


async def test_per_email_cap_across_many_ips(db):
    await make_user(db, "ali@x.com")
    db.add_all(
        LoginAttempt(email="ali@x.com", ip=f"10.0.0.{i % 12}", success=False) for i in range(50)
    )
    await db.commit()
    c = await _client_from("9.9.9.9")
    async with c:
        r = await c.post("/api/auth/login", json={"email": "ali@x.com", "password": PW})
    assert r.status_code == 429
    assert r.json() == {"detail": "too_many_attempts"}


async def test_under_per_email_cap_other_ip_still_ok(db):
    await make_user(db, "ali@x.com")
    db.add_all(
        LoginAttempt(email="ali@x.com", ip=f"10.0.0.{i % 12}", success=False) for i in range(49)
    )
    await db.commit()
    c = await _client_from("9.9.9.9")
    async with c:
        r = await c.post("/api/auth/login", json={"email": "ali@x.com", "password": PW})
    assert r.status_code == 200


async def test_ipv6_same_64_shares_counter(db):
    await make_user(db, "ali@x.com")
    a = await _client_from("2001:db8:1:2::1")
    b = await _client_from("2001:db8:1:2:aaaa:bbbb:cccc:dddd")
    other = await _client_from("2001:db8:1:3::1")
    async with a, b, other:
        for _ in range(5):
            r = await a.post("/api/auth/login", json={"email": "ali@x.com", "password": "x"})
            assert r.status_code == 401
        r = await b.post("/api/auth/login", json={"email": "ali@x.com", "password": PW})
        assert r.status_code == 429
        r = await other.post("/api/auth/login", json={"email": "ali@x.com", "password": PW})
        assert r.status_code == 200
    ips = {x.ip for x in (await db.execute(select(LoginAttempt))).scalars()}
    assert ips == {"2001:db8:1:2::/64", "2001:db8:1:3::/64"}


async def _spray(db, email, n=50):
    db.add_all(LoginAttempt(email=email, ip=f"10.0.0.{i % 12}", success=False) for i in range(n))
    await db.commit()


async def test_known_network_exempt_from_per_email_cap(db):
    await make_user(db, "ali@x.com")
    db.add(LoginAttempt(email="ali@x.com", ip="1.1.1.1", success=True))
    await _spray(db, "ali@x.com")
    known = await _client_from("1.1.1.1")
    fresh = await _client_from("9.9.9.9")
    async with known, fresh:
        r = await fresh.post("/api/auth/login", json={"email": "ali@x.com", "password": PW})
        assert r.status_code == 429
        r = await known.post("/api/auth/login", json={"email": "ali@x.com", "password": PW})
        assert r.status_code == 200


async def test_known_network_older_than_30_days_not_exempt(db):
    await make_user(db, "ali@x.com")
    db.add(
        LoginAttempt(
            email="ali@x.com",
            ip="1.1.1.1",
            success=True,
            at=datetime.now(timezone.utc) - timedelta(days=31),
        )
    )
    await _spray(db, "ali@x.com")
    known = await _client_from("1.1.1.1")
    async with known:
        r = await known.post("/api/auth/login", json={"email": "ali@x.com", "password": PW})
    assert r.status_code == 429


async def test_known_network_still_subject_to_per_ip_cap(db):
    await make_user(db, "ali@x.com")
    db.add(LoginAttempt(email="ali@x.com", ip="1.1.1.1", success=True))
    await db.commit()
    known = await _client_from("1.1.1.1")
    async with known:
        for _ in range(5):
            await known.post("/api/auth/login", json={"email": "ali@x.com", "password": "x"})
        r = await known.post("/api/auth/login", json={"email": "ali@x.com", "password": PW})
    assert r.status_code == 429


def test_client_key_normalization():
    assert client_key("::ffff:1.2.3.4") == "1.2.3.4"
    assert client_key("1.2.3.4") == "1.2.3.4"
    assert client_key("2001:db8:1:2::1") == "2001:db8:1:2::/64"
    assert client_key("garbage") == "" and client_key(None) == ""


async def test_per_ip_cap_across_many_emails(db):
    await make_user(db, "ali@x.com")
    attacker = await _client_from("1.2.3.4")
    other = await _client_from("5.6.7.8")
    async with attacker, other:
        for i in range(30):
            r = await attacker.post(
                "/api/auth/login", json={"email": f"kisi{i}@x.com", "password": "x"}
            )
            assert r.status_code == 401, i
        r = await attacker.post("/api/auth/login", json={"email": "ali@x.com", "password": PW})
        assert r.status_code == 429
        assert r.json() == {"detail": "too_many_attempts"}
        r = await other.post("/api/auth/login", json={"email": "ali@x.com", "password": PW})
        assert r.status_code == 200


async def test_per_ip_cap_exempts_known_network(db):
    await make_user(db, "ali@x.com")
    await make_user(db, "veli@x.com")
    db.add(LoginAttempt(email="ali@x.com", ip="1.2.3.4", success=True))
    db.add_all(
        LoginAttempt(email=f"kisi{i}@x.com", ip="1.2.3.4", success=False) for i in range(30)
    )
    await db.commit()
    c = await _client_from("1.2.3.4")
    async with c:
        r = await c.post("/api/auth/login", json={"email": "ali@x.com", "password": PW})
        assert r.status_code == 200
        r = await c.post("/api/auth/login", json={"email": "veli@x.com", "password": PW})
        assert r.status_code == 429
        assert r.json() == {"detail": "too_many_attempts"}


async def test_known_network_still_limited_per_email_ip(db):
    await make_user(db, "ali@x.com")
    db.add(LoginAttempt(email="ali@x.com", ip="1.2.3.4", success=True))
    db.add_all(LoginAttempt(email="ali@x.com", ip="1.2.3.4", success=False) for _ in range(5))
    await db.commit()
    c = await _client_from("1.2.3.4")
    async with c:
        r = await c.post("/api/auth/login", json={"email": "ali@x.com", "password": PW})
    assert r.status_code == 429


async def test_logout_clears_cookie_with_same_attributes(client, db):
    await make_user(db, "ali@x.com")
    await login(client, "ali@x.com")
    r = await client.post("/api/auth/logout")
    cookie = r.headers["set-cookie"].lower()
    assert "hai_session=" in cookie and "max-age=0" in cookie
    assert "path=/" in cookie and "httponly" in cookie and "samesite=lax" in cookie


async def test_login_field_length_limits(client):
    r = await client.post(
        "/api/auth/login", json={"email": "a" * 310 + "@example.com", "password": PW}
    )
    assert r.status_code == 422 and r.json() == {"detail": "invalid_input"}
    r = await client.post("/api/auth/login", json={"email": "a@example.com", "password": "p" * 1025})
    assert r.status_code == 422 and r.json() == {"detail": "invalid_input"}
