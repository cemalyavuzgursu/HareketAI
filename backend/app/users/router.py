import uuid
from datetime import datetime
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, EmailStr, Field, field_validator, model_validator
from sqlalchemy import func, select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.router import MeOut, me_out
from app.db import get_db
from app.models import Department, Role, User
from app.security.passwords import (
    MAX_PASSWORD_LENGTH,
    hash_password_async,
    validate_password_strength,
)
from app.security.sessions import delete_user_sessions, require_admin
from app.text import MAX_EMAIL_LENGTH, MAX_NAME_LENGTH, normalize_email

router = APIRouter(prefix="/api/admin/users", tags=["admin-users"])

ADMIN_LOCK_KEY = 424243
SystemRole = Literal["admin", "user"]


class UserOut(MeOut):
    is_active: bool
    last_login_at: datetime | None = None
    created_at: datetime


def _clean_name(v: str) -> str:
    v = " ".join(v.split())
    if not v:
        raise ValueError("name required")
    return v


class UserCreate(BaseModel):
    email: EmailStr = Field(max_length=MAX_EMAIL_LENGTH)
    full_name: str = Field(max_length=MAX_NAME_LENGTH)
    password: str = Field(max_length=MAX_PASSWORD_LENGTH)
    system_role: SystemRole = "user"
    department_id: uuid.UUID | None = None
    role_id: uuid.UUID | None = None

    @field_validator("full_name")
    @classmethod
    def _name(cls, v: str) -> str:
        return _clean_name(v)

    @field_validator("email")
    @classmethod
    def _email(cls, v: str) -> str:
        return normalize_email(v)


class UserPatch(BaseModel):
    full_name: str | None = Field(default=None, max_length=MAX_NAME_LENGTH)
    department_id: uuid.UUID | None = None
    role_id: uuid.UUID | None = None
    system_role: SystemRole | None = None
    is_active: bool | None = None
    password: str | None = Field(default=None, max_length=MAX_PASSWORD_LENGTH)

    @field_validator("full_name")
    @classmethod
    def _name(cls, v: str | None) -> str | None:
        return None if v is None else _clean_name(v)

    @model_validator(mode="after")
    def _only_assignments_nullable(self):
        # An explicit null clears department/role; on any other field it is invalid.
        for field in self.model_fields_set - {"department_id", "role_id"}:
            if getattr(self, field) is None:
                raise ValueError(f"{field} cannot be null")
        return self


def _err(status: int, code: str) -> HTTPException:
    return HTTPException(status_code=status, detail=code)


async def _check_assignments(db: AsyncSession, department_id, role_id) -> None:
    if department_id is not None and await db.get(Department, department_id) is None:
        raise _err(422, "unknown_department")
    if role_id is not None and await db.get(Role, role_id) is None:
        raise _err(422, "unknown_role")


@router.get("", response_model=list[UserOut])
async def list_users(db: AsyncSession = Depends(get_db), _: User = Depends(require_admin)):
    users = (
        await db.execute(select(User).order_by(func.lower(User.full_name), User.email))
    ).scalars()
    return [await _user_out(db, u) for u in users]


async def _user_out(db: AsyncSession, user: User) -> UserOut:
    base = await me_out(db, user)
    return UserOut(
        **base.model_dump(),
        is_active=user.is_active,
        last_login_at=user.last_login_at,
        created_at=user.created_at,
    )


@router.post("", status_code=201, response_model=UserOut)
async def create_user(
    body: UserCreate, db: AsyncSession = Depends(get_db), _: User = Depends(require_admin)
):
    validate_password_strength(body.password)
    await _check_assignments(db, body.department_id, body.role_id)
    password_hash = await hash_password_async(body.password)
    user = User(
        email=body.email,
        full_name=body.full_name,
        password_hash=password_hash,
        auth_provider="local",
        system_role=body.system_role,
        department_id=body.department_id,
        role_id=body.role_id,
    )
    db.add(user)
    try:
        await db.commit()  # unique(email) is the arbiter, also for concurrent creates
    except IntegrityError:
        await db.rollback()
        raise _err(409, "email_taken")
    await db.refresh(user)
    return await _user_out(db, user)


@router.patch("/{user_id}", response_model=UserOut)
async def update_user(
    user_id: uuid.UUID,
    body: UserPatch,
    db: AsyncSession = Depends(get_db),
    admin: User = Depends(require_admin),
):
    changes = {f: getattr(body, f) for f in body.model_fields_set}
    if changes.get("is_active") is False and user_id == admin.id:
        raise _err(409, "cannot_deactivate_self")
    if "department_id" in changes or "role_id" in changes:
        await _check_assignments(db, changes.get("department_id"), changes.get("role_id"))
    new_hash = None
    if "password" in changes:
        validate_password_strength(changes["password"])
        new_hash = await hash_password_async(changes["password"])

    # Admin-set changes are serialized; the target is re-read under the lock so the
    # last-admin count and the update see the same state, in this one transaction.
    await db.execute(text("SELECT pg_advisory_xact_lock(:k)"), {"k": ADMIN_LOCK_KEY})
    target = (
        await db.execute(
            select(User).where(User.id == user_id).with_for_update().execution_options(populate_existing=True)
        )
    ).scalar_one_or_none()
    if target is None:
        raise _err(404, "not_found")
    if new_hash is not None and target.auth_provider != "local":
        raise _err(422, "not_local_user")

    was_active_admin = target.is_active and target.system_role == "admin"
    stays_active_admin = changes.get("is_active", target.is_active) and (
        changes.get("system_role", target.system_role) == "admin"
    )
    if was_active_admin and not stays_active_admin:
        others = (
            await db.execute(
                select(func.count())
                .select_from(User)
                .where(User.system_role == "admin", User.is_active.is_(True), User.id != target.id)
            )
        ).scalar_one()
        if others == 0:
            raise _err(409, "last_admin")

    for field in ("full_name", "department_id", "role_id", "system_role", "is_active"):
        if field in changes:
            setattr(target, field, changes[field])
    if new_hash is not None:
        target.password_hash = new_hash
    if changes.get("is_active") is False or new_hash is not None:
        await delete_user_sessions(db, target.id)  # commits the update and the delete together
    else:
        await db.commit()
    await db.refresh(target)
    return await _user_out(db, target)
