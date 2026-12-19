import pytest
from sqlalchemy.exc import IntegrityError

from app.models import Department, User
from app.text import name_key, normalize_email


def _user(email: str, **kw) -> User:
    return User(email=normalize_email(email), full_name="Test", **kw)


async def test_user_email_unique(db):
    db.add(_user("Ali@Hareket.com"))
    await db.commit()
    db.add(_user(" ali@hareket.com "))
    with pytest.raises(IntegrityError):
        await db.commit()


async def test_department_name_key_unique(db):
    db.add(Department(name="Satış", name_key=name_key("Satış")))
    await db.commit()
    db.add(Department(name="SATIŞ", name_key=name_key("SATIŞ")))
    with pytest.raises(IntegrityError):
        await db.commit()


async def test_department_in_use_restricts_delete(db):
    dep = Department(name="Satış", name_key=name_key("Satış"))
    db.add(dep)
    await db.flush()
    db.add(_user("a@b.com", department_id=dep.id))
    await db.commit()
    await db.delete(dep)
    with pytest.raises(IntegrityError):
        await db.commit()
