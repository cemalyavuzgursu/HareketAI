from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from app.db import get_db
from app.integrations.registry import INTEGRATIONS
from app.integrations.service import (
    get_definition,
    get_integration_view,
    get_test_values,
    save_integration,
)
from app.integrations.testers import TESTERS
from app.models import User
from app.security.sessions import require_admin

router = APIRouter(prefix="/api/admin/integrations", tags=["admin-integrations"])


MAX_VALUE_LENGTH = 4096
SECRET_UNREADABLE_MESSAGE = "Kayıtlı anahtar okunamadı, lütfen yeniden girin."


class ValuesIn(BaseModel):
    values: dict[str, Annotated[str, Field(max_length=MAX_VALUE_LENGTH)]]


class TestOut(BaseModel):
    ok: bool
    message: str


@router.get("")
async def list_integrations(
    db: AsyncSession = Depends(get_db), _admin: User = Depends(require_admin)
):
    return [await get_integration_view(db, key) for key in INTEGRATIONS]


@router.put("/{key}")
async def put_integration(
    key: str,
    body: ValuesIn,
    db: AsyncSession = Depends(get_db),
    admin: User = Depends(require_admin),
):
    get_definition(key)
    await save_integration(db, key, body.values, admin)
    return await get_integration_view(db, key)


@router.post("/{key}/test", response_model=TestOut)
async def test_integration(
    key: str,
    body: ValuesIn,
    db: AsyncSession = Depends(get_db),
    _admin: User = Depends(require_admin),
):
    defn = get_definition(key)
    tester = TESTERS.get(key)
    if not defn.testable or tester is None:
        raise HTTPException(status_code=404, detail="not_found")
    values, unreadable = await get_test_values(db, key, body.values)
    for f in defn.fields:
        if f.required and not values.get(f.name):
            if f.name in unreadable:
                return TestOut(ok=False, message=SECRET_UNREADABLE_MESSAGE)
            return TestOut(ok=False, message=f"Eksik alan: {f.label}")
    result = await tester(values)
    return TestOut(ok=result.ok, message=result.message)
