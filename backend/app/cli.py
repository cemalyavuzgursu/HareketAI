"""Geliştirme yardımcıları. Kullanım: python -m app.cli reset-db --yes"""

import argparse
import asyncio
import sys

from sqlalchemy import text

from app.config import get_settings
from app.db import Base, engine
import app.models  # noqa: F401  (tabloları Base.metadata'ya kaydeder)

REFUSAL = "Yalnızca geliştirme ortamında çalışır (APP_ENV=dev)."


async def _truncate_all() -> None:
    names = ", ".join(f'"{t.name}"' for t in Base.metadata.sorted_tables)
    async with engine.begin() as conn:
        await conn.execute(text(f"TRUNCATE {names} RESTART IDENTITY CASCADE"))
    await engine.dispose()


def reset_db() -> int:
    settings = get_settings()
    if settings.app_env != "dev":
        print(REFUSAL, file=sys.stderr)
        return 1
    asyncio.run(_truncate_all())
    (settings.data_dir / "master.key").unlink(missing_ok=True)
    print("Veritabanı sıfırlandı.")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="app.cli")
    sub = parser.add_subparsers(dest="command", required=True)
    reset = sub.add_parser("reset-db", help="Geliştirme veritabanını sıfırla")
    reset.add_argument("--yes", action="store_true", required=True)
    parser.parse_args(argv)
    return reset_db()


if __name__ == "__main__":
    sys.exit(main())
