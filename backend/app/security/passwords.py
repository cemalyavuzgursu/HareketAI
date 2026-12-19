from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError
from fastapi import HTTPException

_hasher = PasswordHasher()


def hash_password(p: str) -> str:
    return _hasher.hash(p)


def verify_password(hash: str, p: str) -> bool:
    try:
        return _hasher.verify(hash, p)
    except (VerificationError, InvalidHashError):
        return False


MIN_PASSWORD_LENGTH = 10


def validate_password_strength(p: str) -> None:
    """Single source of the password policy; raises 422 weak_password."""
    if len(p) < MIN_PASSWORD_LENGTH:
        raise HTTPException(status_code=422, detail="weak_password")
