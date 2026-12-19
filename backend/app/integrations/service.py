from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.integrations.registry import INTEGRATIONS, FieldDef, IntegrationDef
from app.models import IntegrationSetting, User
from app.security.crypto import (
    DecryptionError,
    decrypt,
    encrypt,
    load_or_create_master_key,
    mask_secret,
)

SECRET_UNREADABLE = "secret_unreadable"


class IntegrationUnavailable(Exception):
    def __init__(self, key: str):
        super().__init__(f"integration unavailable: {key}")
        self.key = key


def get_definition(key: str) -> IntegrationDef:
    defn = INTEGRATIONS.get(key)
    if defn is None:
        raise HTTPException(status_code=404, detail="not_found")
    return defn


async def _row(db: AsyncSession, key: str) -> IntegrationSetting | None:
    return (
        await db.execute(select(IntegrationSetting).where(IntegrationSetting.key == key))
    ).scalar_one_or_none()


def _decrypt_secret(token: str) -> str | None:
    """Plaintext, or None when it cannot be read (lost/changed key, corrupt data)."""
    try:
        key = load_or_create_master_key(get_settings().data_dir)
        return decrypt(key, token)
    except (DecryptionError, RuntimeError, ValueError):
        return None


def _plain_value(f: FieldDef, stored: dict) -> str | None:
    v = stored.get(f.name)
    return v if v else f.default


async def get_integration_view(db: AsyncSession, key: str) -> dict:
    defn = get_definition(key)
    row = await _row(db, key)
    values = (row.values if row else None) or {}
    secrets = (row.secrets if row else None) or {}
    error: str | None = None
    configured = True
    fields = []
    for f in defn.fields:
        value: str | None = None
        masked: str | None = None
        filled = False
        if f.secret:
            token = secrets.get(f.name)
            if token:
                plain = _decrypt_secret(token)
                if plain is None:
                    error = SECRET_UNREADABLE
                else:
                    masked = mask_secret(plain)
                    filled = True
        else:
            value = _plain_value(f, values)
            filled = bool(value)
        if f.required and not filled:
            configured = False
        fields.append(
            {
                "name": f.name,
                "label": f.label,
                "secret": f.secret,
                "required": f.required,
                "options": f.options,
                "value": value,
                "masked": masked,
            }
        )
    return {
        "key": key,
        "title": defn.title,
        "configured": configured and error is None,
        "error": error,
        "fields": fields,
    }


async def save_integration(
    db: AsyncSession, key: str, values: dict[str, str], user: User
) -> None:
    defn = get_definition(key)
    by_name = {f.name: f for f in defn.fields}
    if any(name not in by_name for name in values):
        raise HTTPException(status_code=422, detail="unknown_field")

    # Create-if-missing then lock, so concurrent first saves don't collide.
    await db.execute(pg_insert(IntegrationSetting).values(key=key).on_conflict_do_nothing())
    row = (
        await db.execute(
            select(IntegrationSetting)
            .where(IntegrationSetting.key == key)
            .with_for_update()
            .execution_options(populate_existing=True)
        )
    ).scalar_one()

    new_values = dict(row.values or {})
    new_secrets = dict(row.secrets or {})
    master: bytes | None = None
    for name, value in values.items():
        f = by_name[name]
        if f.secret:
            if not value:
                continue  # keep stored ciphertext
            if master is None:
                master = load_or_create_master_key(get_settings().data_dir)
            new_secrets[name] = encrypt(master, value)
        elif value:
            new_values[name] = value
        else:
            new_values.pop(name, None)  # cleared -> default applies
    row.values = new_values
    row.secrets = new_secrets
    row.updated_by = user.id
    await db.commit()


async def _load_values(db: AsyncSession, key: str, *, strict: bool) -> dict[str, str]:
    defn = get_definition(key)
    row = await _row(db, key)
    values = (row.values if row else None) or {}
    secrets = (row.secrets if row else None) or {}
    out: dict[str, str] = {}
    for f in defn.fields:
        if f.secret:
            token = secrets.get(f.name)
            if not token:
                continue
            plain = _decrypt_secret(token)
            if plain is None:
                if strict:
                    raise IntegrationUnavailable(key)
                continue
            out[f.name] = plain
        else:
            v = _plain_value(f, values)
            if v:
                out[f.name] = v
    return out


async def get_integration_values(db: AsyncSession, key: str) -> dict[str, str]:
    """Decrypted values for server-side use only. Never return these from the API."""
    return await _load_values(db, key, strict=True)


async def get_test_values(db: AsyncSession, key: str, overrides: dict[str, str]) -> dict[str, str]:
    """Saved values overlaid with unsaved non-empty ones (test before saving)."""
    defn = get_definition(key)
    names = {f.name for f in defn.fields}
    if any(n not in names for n in overrides):
        raise HTTPException(status_code=422, detail="unknown_field")
    merged = await _load_values(db, key, strict=False)
    merged.update({k: v for k, v in overrides.items() if v})
    return merged
