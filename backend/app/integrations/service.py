from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.integrations.registry import INTEGRATIONS, FieldDef, IntegrationDef
from app.models import IntegrationSetting, User
from app.security.crypto import (
    DecryptionError,
    MasterKeyError,
    decrypt,
    encrypt,
    load_or_create_master_key,
    mask_secret,
)

SECRET_UNREADABLE = "secret_unreadable"
PROVIDER_NOT_CONFIGURED = "provider_not_configured"
INVALID_VALUE = "invalid_value"
MASTER_KEY_INVALID = "master_key_invalid"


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


def _master_key() -> bytes:
    """Raises MasterKeyError (wrong size) or OSError (/data unreadable/unwritable)."""
    return load_or_create_master_key(get_settings().data_dir)


def _decrypt_secret(token: str) -> str | None:
    """Plaintext, or None when it cannot be read (lost/changed/broken key, corrupt data)."""
    try:
        return decrypt(_master_key(), token)
    except (DecryptionError, MasterKeyError, OSError, ValueError):
        return None


def _invalid_value() -> HTTPException:
    return HTTPException(status_code=422, detail=INVALID_VALUE)


def _is_visible_ascii(v: str) -> bool:
    # Secrets travel in HTTP headers/forms; spaces, control and non-ASCII characters
    # (e.g. a zero-width space pasted along with the key) can only be copy mistakes.
    return all(0x20 < ord(c) < 0x7F for c in v)


def clean_values(defn: IntegrationDef, values: dict[str, str]) -> dict[str, str]:
    """Trim and validate submitted values. An empty result means "not given"."""
    by_name = {f.name: f for f in defn.fields}
    if any(name not in by_name for name in values):
        raise HTTPException(status_code=422, detail="unknown_field")
    cleaned: dict[str, str] = {}
    for name, raw in values.items():
        f = by_name[name]
        v = raw.strip()
        if v and f.secret and not _is_visible_ascii(v):
            raise _invalid_value()
        if v and f.options is not None and v not in f.options:
            raise _invalid_value()
        cleaned[name] = v
    return cleaned


def _plain_value(f: FieldDef, stored: dict) -> str | None:
    v = stored.get(f.name)
    if not v or (f.options is not None and v not in f.options):
        return f.default  # unset, or an option that no longer exists (e.g. a retired model)
    return v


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
                "option_labels": f.option_labels,
                "value": value,
                "masked": masked,
            }
        )
    return {
        "key": key,
        "title": defn.title,
        "testable": defn.testable,
        "configured": configured and error is None,
        "error": error,
        "fields": fields,
    }


async def save_integration(
    db: AsyncSession, key: str, values: dict[str, str], user: User
) -> None:
    defn = get_definition(key)
    by_name = {f.name: f for f in defn.fields}
    values = clean_values(defn, values)
    if key == "ai" and values.get("provider"):
        # Activating a provider with no usable key would only break the chat later.
        if not (await get_integration_view(db, values["provider"]))["configured"]:
            raise HTTPException(status_code=422, detail=PROVIDER_NOT_CONFIGURED)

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
                try:
                    master = _master_key()
                except (MasterKeyError, OSError):
                    await db.rollback()
                    raise HTTPException(status_code=500, detail=MASTER_KEY_INVALID) from None
            new_secrets[name] = encrypt(master, value)
        elif value:
            new_values[name] = value
        else:
            new_values.pop(name, None)  # cleared -> default applies
    row.values = new_values
    row.secrets = new_secrets
    row.updated_by = user.id
    await db.commit()


async def _load_values(db: AsyncSession, key: str) -> tuple[dict[str, str], set[str]]:
    """Saved values, plus the names of saved secrets that could not be decrypted."""
    defn = get_definition(key)
    row = await _row(db, key)
    values = (row.values if row else None) or {}
    secrets = (row.secrets if row else None) or {}
    out: dict[str, str] = {}
    unreadable: set[str] = set()
    for f in defn.fields:
        if f.secret:
            token = secrets.get(f.name)
            if not token:
                continue
            plain = _decrypt_secret(token)
            if plain is None:
                unreadable.add(f.name)
                continue
            out[f.name] = plain
        else:
            v = _plain_value(f, values)
            if v:
                out[f.name] = v
    return out, unreadable


async def get_ai_provider(db: AsyncSession) -> str:
    """Key of the AI provider the chat should use ("anthropic" or "gemini")."""
    values, _ = await _load_values(db, "ai")
    return values["provider"]


async def get_integration_values(db: AsyncSession, key: str) -> dict[str, str]:
    """Decrypted values for server-side use only. Never return these from the API."""
    out, unreadable = await _load_values(db, key)
    if unreadable:
        raise IntegrationUnavailable(key)
    return out


async def get_test_values(
    db: AsyncSession, key: str, overrides: dict[str, str]
) -> tuple[dict[str, str], set[str]]:
    """Saved values overlaid with unsaved non-empty ones (test before saving), plus the
    names of saved secrets that could not be read and were not supplied."""
    defn = get_definition(key)
    overrides = {k: v for k, v in clean_values(defn, overrides).items() if v}
    merged, unreadable = await _load_values(db, key)
    merged.update(overrides)
    return merged, unreadable - overrides.keys()
