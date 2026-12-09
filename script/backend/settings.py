"""Environment settings loaded from the project's .env file."""

import os
from pathlib import Path

from dotenv import load_dotenv

from script.backend.exceptions import EnvNotFoundError
from script.backend.logs import logger

ENV_FILE = Path(__file__).resolve().parents[2] / ".env"


class Settings:
    def __init__(self) -> None:
        if ENV_FILE.is_file():
            logger.info(f"Loading environment from {ENV_FILE}")
            load_dotenv(ENV_FILE)
        else:
            logger.warning(".env not found; using process environment only")
            load_dotenv()

        self.requireds: dict[str, str] = {}
        self.optionals: dict[str, str | None] = {}

    def get_requireds(self, names: str | list[str]) -> None:
        """Store required env vars in self.requireds; raise EnvNotFoundError if any is missing or empty."""
        keys = [names] if isinstance(names, str) else names

        missing = [key for key in keys if not (os.getenv(key) or "").strip()]
        if missing:
            logger.error(f"Required environment variable(s) not found: {', '.join(missing)}")
            raise EnvNotFoundError(missing)

        found = {key: os.environ[key] for key in keys}
        self.requireds.update(found)
        logger.info(f"Required environment variable(s) loaded: {', '.join(keys)}")

    def get_optionals(self, names: str | list[str]) -> None:
        """Store optional env vars in self.optionals; missing or empty ones become None."""
        keys = [names] if isinstance(names, str) else names

        found = {key: (os.getenv(key) or "").strip() and os.environ[key] or None for key in keys}
        self.optionals.update(found)
        logger.info(f"Optional environment variable(s) loaded: {', '.join(keys)}")
