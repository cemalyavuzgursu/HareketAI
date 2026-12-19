import asyncio

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError
from fastapi import HTTPException
from starlette.concurrency import run_in_threadpool

_hasher = PasswordHasher()

# argon2 is memory/CPU heavy; cap concurrent hashes per worker so a burst of logins
# cannot exhaust the threadpool or RAM. Request handlers use the *_async helpers.
MAX_CONCURRENT_HASHES = 4
_hash_slots = asyncio.Semaphore(MAX_CONCURRENT_HASHES)


def hash_password(p: str) -> str:
    return _hasher.hash(p)


def verify_password(hash: str, p: str) -> bool:
    try:
        return _hasher.verify(hash, p)
    except (VerificationError, InvalidHashError):
        return False


async def hash_password_async(p: str) -> str:
    async with _hash_slots:
        return await run_in_threadpool(hash_password, p)


async def verify_password_async(hash: str, p: str) -> bool:
    async with _hash_slots:
        return await run_in_threadpool(verify_password, hash, p)


MIN_PASSWORD_LENGTH = 10
MAX_PASSWORD_LENGTH = 1024


def validate_password_strength(p: str) -> None:
    """Single source of the password policy; raises 422 weak_password."""
    if len(p) < MIN_PASSWORD_LENGTH:
        raise HTTPException(status_code=422, detail="weak_password")
