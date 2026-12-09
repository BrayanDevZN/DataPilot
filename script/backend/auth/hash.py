"""Password hashing with bcrypt."""

import re

import bcrypt

from script.backend.exceptions import HashError
from script.backend.logs import logger

MAX_BYTES = 72
BCRYPT_HASH = re.compile(r"^\$2[abxy]\$\d{2}\$[./A-Za-z0-9]{53}$")


class Hash:
    def __init__(self, rounds: int = 12) -> None:
        self._rounds = rounds

    @staticmethod
    def _encode(password: str, action: str) -> bytes:
        if not isinstance(password, str) or not password:
            logger.error(f"Failed to {action} the password (empty or not a string)")
            raise HashError(action, "the password must be a non-empty string")
        encoded = password.encode("utf-8")
        if len(encoded) > MAX_BYTES:
            logger.error(f"Failed to {action} the password (longer than {MAX_BYTES} bytes)")
            raise HashError(action, f"the password is longer than {MAX_BYTES} bytes")
        return encoded

    def hash_password(self, password: str) -> str:
        encoded = self._encode(password, "hash")
        try:
            hashed = bcrypt.hashpw(encoded, bcrypt.gensalt(rounds=self._rounds)).decode("utf-8")
        except Exception as error:
            logger.error(f"Failed to hash the password ({type(error).__name__})")
            raise HashError("hash", "bcrypt failed") from error
        logger.info("Password hashed")
        return hashed

    def verify_password(self, password: str, hashed: str) -> bool:
        """True when the password matches; HashError when the input or the hash is unusable."""
        encoded = self._encode(password, "verify")
        if not isinstance(hashed, str) or not hashed:
            logger.error("Failed to verify the password (empty hash)")
            raise HashError("verify", "the hash must be a non-empty string")
        if not BCRYPT_HASH.match(hashed):
            logger.error("Failed to verify the password (the hash is not a bcrypt hash)")
            raise HashError("verify", "the hash is not a valid bcrypt hash")
        try:
            matches = bcrypt.checkpw(encoded, hashed.encode("utf-8"))
        except Exception as error:
            logger.error(f"Failed to verify the password ({type(error).__name__})")
            raise HashError("verify", "the hash is not a valid bcrypt hash") from error
        logger.info("Password verified")
        return matches
