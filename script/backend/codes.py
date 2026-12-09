"""One-time verification codes kept in the cache (create account, change password, two-factor)."""

from secrets import randbelow

from script.backend.exceptions import CacheOperationError
from script.backend.logs import logger
from script.backend.repository.cache.manage import CacheManager

VALID_TYPES = {"create_account", "change_password", "auth2", "delete_account"}
CODE_TTL = 60


class VerificationCodes:
    def __init__(self, cache: CacheManager) -> None:
        self.cache = cache

    @staticmethod
    def _key(kind: str, email: str) -> str:
        if kind not in VALID_TYPES:
            raise ValueError("Unknown verification code type")
        return f"{kind}:{str(email).strip().lower()}"

    async def issue(self, kind: str, email: str) -> str:
        """A new six-digit code for the email, valid for CODE_TTL seconds; it replaces the previous one."""
        code = f"{randbelow(1_000_000):06d}"
        await self.cache.operations.set_key(self._key(kind, email), code, ex=CODE_TTL)
        return code

    async def delete(self, kind: str, email: str) -> None:
        await self.cache.operations.delete_keys(self._key(kind, email))

    async def consume(self, kind: str, email: str, code: str) -> bool:
        """True when `code` is the one issued for the email; a correct code works only once."""
        key = self._key(kind, email)
        try:
            stored = await self.cache.operations.get_key(key)
            if stored is None or str(stored) != str(code):
                return False
            return await self.cache.operations.delete_keys(key) == 1
        except CacheOperationError:
            logger.error("The verification code could not be checked")
            return False
