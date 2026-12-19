import uuid

from fastapi import APIRouter, Depends, HTTPException, Response
from pydantic import BaseModel, Field, field_validator
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.db import get_db
from app.models import Department, Role, User
from app.security.sessions import require_admin
from app.text import MAX_NAME_LENGTH, name_key

# Which users column points at each named table.
_USER_FK = {Department: User.department_id, Role: User.role_id}


class NameIn(BaseModel):
    name: str = Field(max_length=MAX_NAME_LENGTH)

    @field_validator("name")
    @classmethod
    def _name_required(cls, v: str) -> str:
        v = " ".join(v.split())
        if not v:
            raise ValueError("name required")
        return v


class NamedOut(BaseModel):
    id: uuid.UUID
    name: str
    user_count: int


def _name_taken() -> HTTPException:
    return HTTPException(status_code=409, detail="name_taken")


def make_named_router(model, prefix: str) -> APIRouter:
    """CRUD router (admin only) for a table with unique `name`/`name_key`."""
    router = APIRouter(
        prefix=f"/api/admin/{prefix}",
        tags=[f"admin-{prefix}"],
        dependencies=[Depends(require_admin)],
    )
    user_fk = _USER_FK[model]

    async def _user_count(db: AsyncSession, item_id: uuid.UUID) -> int:
        q = select(func.count()).select_from(User).where(user_fk == item_id)
        return (await db.execute(q)).scalar_one()

    async def _get_or_404(db: AsyncSession, item_id: uuid.UUID):
        item = await db.get(model, item_id)
        if item is None:
            raise HTTPException(status_code=404, detail="not_found")
        return item

    async def _key_taken(db: AsyncSession, key: str, exclude: uuid.UUID | None = None) -> bool:
        q = select(model.id).where(model.name_key == key)
        if exclude is not None:
            q = q.where(model.id != exclude)
        return (await db.execute(q)).first() is not None

    @router.get("", response_model=list[NamedOut])
    async def list_items(db: AsyncSession = Depends(get_db)):
        count = func.count(User.id)
        rows = (
            await db.execute(
                select(model, count)
                .outerjoin(User, user_fk == model.id)
                .group_by(model.id)
                .order_by(model.name_key, model.id)
            )
        ).all()
        return [NamedOut(id=m.id, name=m.name, user_count=c) for m, c in rows]

    @router.post("", status_code=201, response_model=NamedOut)
    async def create_item(body: NameIn, db: AsyncSession = Depends(get_db)):
        key = name_key(body.name)
        if await _key_taken(db, key):
            raise _name_taken()
        item = model(name=body.name, name_key=key)
        db.add(item)
        try:
            await db.commit()
        except IntegrityError:  # concurrent insert of the same name
            await db.rollback()
            raise _name_taken()
        return NamedOut(id=item.id, name=item.name, user_count=0)

    @router.patch("/{item_id}", response_model=NamedOut)
    async def rename_item(item_id: uuid.UUID, body: NameIn, db: AsyncSession = Depends(get_db)):
        item = await _get_or_404(db, item_id)
        key = name_key(body.name)
        if await _key_taken(db, key, exclude=item.id):
            raise _name_taken()
        item.name = body.name
        item.name_key = key
        try:
            await db.commit()
        except IntegrityError:
            await db.rollback()
            raise _name_taken()
        return NamedOut(id=item_id, name=body.name, user_count=await _user_count(db, item_id))

    @router.delete("/{item_id}", status_code=204)
    async def delete_item(item_id: uuid.UUID, db: AsyncSession = Depends(get_db)):
        item = await _get_or_404(db, item_id)
        if await _user_count(db, item_id) > 0:
            raise HTTPException(status_code=409, detail="in_use")
        await db.delete(item)
        try:
            await db.commit()
        except IntegrityError:  # a user was assigned concurrently (FK RESTRICT)
            await db.rollback()
            raise HTTPException(status_code=409, detail="in_use")
        return Response(status_code=204)

    return router


departments_router = make_named_router(Department, "departments")
roles_router = make_named_router(Role, "roles")
