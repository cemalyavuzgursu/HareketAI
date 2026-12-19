import ipaddress
import uuid
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from pydantic import BaseModel, Field
from sqlalchemy import func, select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.db import get_db
from app.models import Department, LoginAttempt, Role, Session, User
from app.security.passwords import MAX_PASSWORD_LENGTH, hash_password, verify_password_async
from app.security.sessions import (
    SESSION_COOKIE,
    clear_session_cookie,
    create_session,
    current_user,
    hash_token,
    set_session_cookie,
)
from app.text import MAX_EMAIL_LENGTH, normalize_email

router = APIRouter(prefix="/api/auth", tags=["auth"])

MAX_FAILED_PER_EMAIL_IP = 5
MAX_FAILED_PER_EMAIL = 50
MAX_FAILED_PER_IP = 30  # across all emails, so one client cannot spray many accounts
KNOWN_NETWORK_WINDOW = timedelta(days=30)
ATTEMPT_WINDOW = timedelta(minutes=15)
LOCK_NS_EMAIL = 1001
LOCK_NS_IP = 1002

# Verified against for unknown/passwordless accounts so response time doesn't leak existence.
_DUMMY_HASH = hash_password("dummy-password-for-timing")


def client_key(host: str | None) -> str:
    """IPv4: full address. IPv6: its /64 network. Empty/unparseable: ''."""
    if not host:
        return ""
    try:
        addr = ipaddress.ip_address(host)
    except ValueError:
        return ""
    if addr.version == 6 and addr.ipv4_mapped is not None:
        return str(addr.ipv4_mapped)
    if addr.version == 6:
        return str(ipaddress.ip_network(f"{addr}/64", strict=False))
    return str(addr)


class IdName(BaseModel):
    id: uuid.UUID
    name: str


class MeOut(BaseModel):
    id: uuid.UUID
    email: str
    full_name: str
    system_role: str
    auth_provider: str
    department: IdName | None = None
    role: IdName | None = None


class LoginIn(BaseModel):
    email: str = Field(max_length=MAX_EMAIL_LENGTH)
    password: str = Field(max_length=MAX_PASSWORD_LENGTH)


async def me_out(db: AsyncSession, user: User) -> MeOut:
    department = await db.get(Department, user.department_id) if user.department_id else None
    role = await db.get(Role, user.role_id) if user.role_id else None
    return MeOut(
        id=user.id,
        email=user.email,
        full_name=user.full_name,
        system_role=user.system_role,
        auth_provider=user.auth_provider,
        department=IdName(id=department.id, name=department.name) if department else None,
        role=IdName(id=role.id, name=role.name) if role else None,
    )


def _invalid_credentials() -> HTTPException:
    return HTTPException(status_code=401, detail="invalid_credentials")


@router.post("/login", response_model=MeOut)
async def login(
    body: LoginIn, request: Request, response: Response, db: AsyncSession = Depends(get_db)
) -> MeOut:
    email = normalize_email(body.email)
    ip = client_key(request.client.host if request.client else None)

    # Serialize all attempts for this email, then for this client: counts -> verify ->
    # insert run in one transaction under these locks (released on commit/rollback).
    # Separate lock namespaces, always taken email first, so they cannot deadlock.
    lock = text("SELECT pg_advisory_xact_lock(:ns, hashtext(:key))")
    await db.execute(lock, {"ns": LOCK_NS_EMAIL, "key": email})
    await db.execute(lock, {"ns": LOCK_NS_IP, "key": ip})

    # Lockouts are checked before any password verification.
    per_ip = (
        await db.execute(
            select(func.count())
            .select_from(LoginAttempt)
            .where(
                LoginAttempt.ip == ip,
                LoginAttempt.success.is_(False),
                LoginAttempt.at > func.now() - ATTEMPT_WINDOW,
            )
        )
    ).scalar_one()
    window = (
        LoginAttempt.email == email,
        LoginAttempt.success.is_(False),
        LoginAttempt.at > func.now() - ATTEMPT_WINDOW,
    )
    per_email = (
        await db.execute(select(func.count()).select_from(LoginAttempt).where(*window))
    ).scalar_one()
    per_email_ip = (
        await db.execute(
            select(func.count()).select_from(LoginAttempt).where(*window, LoginAttempt.ip == ip)
        )
    ).scalar_one()
    over_pair_cap = per_email_ip >= MAX_FAILED_PER_EMAIL_IP  # applies to everyone
    over_ip_cap = per_ip >= MAX_FAILED_PER_IP
    over_email_cap = per_email >= MAX_FAILED_PER_EMAIL
    if over_ip_cap or over_email_cap:
        # A network that already logged in successfully for this email is exempt from the
        # per-email and per-IP caps, so spraying from elsewhere (or from a shared office
        # NAT) cannot lock the real user out.
        known = (
            await db.execute(
                select(func.count())
                .select_from(LoginAttempt)
                .where(
                    LoginAttempt.email == email,
                    LoginAttempt.ip == ip,
                    LoginAttempt.success.is_(True),
                    LoginAttempt.at > func.now() - KNOWN_NETWORK_WINDOW,
                )
            )
        ).scalar_one()
        if known:
            over_ip_cap = over_email_cap = False
    if over_pair_cap or over_ip_cap or over_email_cap:
        await db.rollback()
        raise HTTPException(status_code=429, detail="too_many_attempts")

    user = (await db.execute(select(User).where(User.email == email))).scalar_one_or_none()
    if user is not None and user.password_hash:
        ok = await verify_password_async(user.password_hash, body.password)
    else:
        await verify_password_async(_DUMMY_HASH, body.password)
        ok = False
    ok = ok and user is not None and user.is_active

    db.add(LoginAttempt(email=email, ip=ip, success=ok))
    if not ok:
        await db.commit()
        raise _invalid_credentials()

    assert user is not None
    user.last_login_at = datetime.now(timezone.utc)
    await db.commit()
    token = await create_session(db, user)
    set_session_cookie(response, token, get_settings().cookie_secure)
    return await me_out(db, user)


@router.post("/logout", status_code=204)
async def logout(request: Request, db: AsyncSession = Depends(get_db)) -> Response:
    token = request.cookies.get(SESSION_COOKIE)
    if token:
        session = await db.get(Session, hash_token(token))
        if session is not None:
            await db.delete(session)
            await db.commit()
    response = Response(status_code=204)
    clear_session_cookie(response, get_settings().cookie_secure)
    return response


@router.get("/me", response_model=MeOut)
async def me(user: User = Depends(current_user), db: AsyncSession = Depends(get_db)) -> MeOut:
    return await me_out(db, user)
