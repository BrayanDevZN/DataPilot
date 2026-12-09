"""Build the async database URL."""

import re
from pathlib import Path

from script.backend.logs import logger

DATA_DIR = Path(__file__).resolve().parents[4] / "data"
POSTGRES_SCHEME = re.compile(r"^postgres(?:ql)?(?:\+\w+)?://")


def get_url(url: str | None) -> str:
    if url is None:
        DATA_DIR.mkdir(exist_ok=True)
        logger.info(f"No database url; using sqlite in {DATA_DIR}")
        return f"sqlite+aiosqlite:///{DATA_DIR / 'data.db'}"

    if "asyncpg" in url:
        return url

    if POSTGRES_SCHEME.match(url):
        logger.info("Adding asyncpg driver to the postgres url")
        return POSTGRES_SCHEME.sub("postgresql+asyncpg://", url, count=1)

    return url
