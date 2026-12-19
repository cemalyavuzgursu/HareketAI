import hashlib
import secrets
import uuid
from datetime import datetime, timedelta, timezone

from fastapi import Depends, HTTPException, Request, Response
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db import get_db
from app.models import Session, User

SESSION_COOKIE = "hai_session"
SESSION_TTL = timedelta(days=7)


def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


async def create_session(db: AsyncSession, user: User) -> str:
    token = secrets.token_urlsafe(32)
    db.add(
        Session(
            token_hash=hash_token(token),
            user_id=user.id,
            expires_at=datetime.now(timezone.utc) + SESSION_TTL,
        )
    )
    await db.commit()
    return token


async def delete_user_sessions(db: AsyncSession, user_id: uuid.UUID) -> None:
    await db.execute(delete(Session).where(Session.user_id == user_id))
    await db.commit()


_COOKIE_ATTRS = {"path": "/", "httponly": True, "samesite": "lax"}


def set_session_cookie(response: Response, token: str, secure: bool) -> None:
    response.set_cookie(
        SESSION_COOKIE,
        token,
        max_age=int(SESSION_TTL.total_seconds()),
        secure=secure,
        **_COOKIE_ATTRS,
    )


def clear_session_cookie(response: Response, secure: bool) -> None:
    """Delete with the same attributes it was set with, so every browser drops it."""
    response.delete_cookie(SESSION_COOKIE, secure=secure, **_COOKIE_ATTRS)


def _not_authenticated() -> HTTPException:
    return HTTPException(status_code=401, detail="not_authenticated")


async def current_user(request: Request, db: AsyncSession = Depends(get_db)) -> User:
    token = request.cookies.get(SESSION_COOKIE)
    if not token:
        raise _not_authenticated()
    # Expiry and is_active are re-checked on every request (fail closed).
    row = (
        await db.execute(
            select(User)
            .join(Session, Session.user_id == User.id)
            .where(
                Session.token_hash == hash_token(token),
                Session.expires_at > datetime.now(timezone.utc),
                User.is_active.is_(True),
            )
        )
    ).scalar_one_or_none()
    if row is None:
        raise _not_authenticated()
    return row


async def require_admin(user: User = Depends(current_user)) -> User:
    if user.system_role != "admin":
        raise HTTPException(status_code=403, detail="forbidden")
    return user
