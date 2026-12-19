import asyncio
import threading
import time

from app.security import passwords


async def test_argon2_calls_are_capped_at_4_concurrent(monkeypatch):
    lock = threading.Lock()
    running = 0
    peak = 0

    def slow_verify(_hash, _p):
        nonlocal running, peak
        with lock:
            running += 1
            peak = max(peak, running)
        time.sleep(0.05)
        with lock:
            running -= 1
        return True

    monkeypatch.setattr(passwords, "verify_password", slow_verify)
    results = await asyncio.gather(*[passwords.verify_password_async("h", "p") for _ in range(12)])
    assert all(results)
    assert peak == 4


async def test_async_helpers_roundtrip():
    h = await passwords.hash_password_async("uzun-parola-123")
    assert await passwords.verify_password_async(h, "uzun-parola-123") is True
    assert await passwords.verify_password_async(h, "yanlis-parola") is False
