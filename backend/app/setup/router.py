from fastapi import APIRouter, Depends, HTTPException, Response
from pydantic import BaseModel, EmailStr, Field, field_validator
from sqlalchemy import func, select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.router import MeOut, me_out
from app.config import get_settings
from app.db import get_db
from app.models import User
from app.security.passwords import (
    MAX_PASSWORD_LENGTH,
    hash_password_async,
    validate_password_strength,
)
from app.security.sessions import create_session, set_session_cookie
from app.text import MAX_EMAIL_LENGTH, MAX_NAME_LENGTH, normalize_email

router = APIRouter(prefix="/api/setup", tags=["setup"])

SETUP_LOCK_KEY = 424242


class SetupAdminIn(BaseModel):
    email: EmailStr = Field(max_length=MAX_EMAIL_LENGTH)
    full_name: str = Field(max_length=MAX_NAME_LENGTH)
    password: str = Field(max_length=MAX_PASSWORD_LENGTH)

    @field_validator("full_name")
    @classmethod
    def _full_name_required(cls, v: str) -> str:
        v = v.strip()
        if not v:
            raise ValueError("full_name required")
        return v


async def _user_count(db: AsyncSession) -> int:
    return (await db.execute(select(func.count()).select_from(User))).scalar_one()


@router.get("/status")
async def setup_status(db: AsyncSession = Depends(get_db)) -> dict[str, bool]:
    return {"needs_admin": await _user_count(db) == 0}


@router.post("/admin", status_code=201, response_model=MeOut)
async def create_first_admin(
    body: SetupAdminIn, response: Response, db: AsyncSession = Depends(get_db)
) -> MeOut:
    # Cheap unlocked pre-check so a finished setup never pays for argon2 (unauthenticated
    # endpoint). The locked re-check below stays the authority.
    if await _user_count(db) > 0:
        await db.rollback()
        raise HTTPException(status_code=409, detail="setup_already_done")
    validate_password_strength(body.password)
    # Hash before taking the lock so the critical section stays short.
    password_hash = await hash_password_async(body.password)

    # Lock, count and insert share one transaction: a concurrent call blocks here
    # until we commit, then sees the new user and gets 409.
    await db.execute(text("SELECT pg_advisory_xact_lock(:k)"), {"k": SETUP_LOCK_KEY})
    if await _user_count(db) > 0:
        await db.rollback()
        raise HTTPException(status_code=409, detail="setup_already_done")

    user = User(
        email=normalize_email(body.email),
        full_name=body.full_name,
        password_hash=password_hash,
        system_role="admin",
        auth_provider="local",
    )
    db.add(user)
    await db.commit()
    await db.refresh(user)

    token = await create_session(db, user)
    set_session_cookie(response, token, get_settings().cookie_secure)
    return await me_out(db, user)
