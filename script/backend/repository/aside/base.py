"""Cache-aside logic shared by every table.

- create: write to the database, then store the record in the cache (ttl 70s).
- get:    read the cache; on a miss read the database and store the record.
- update / delete: change the database, then delete the record from the cache.

Records are returned as dicts. A cache failure never breaks a request: reads
and writes fall back to the database and the failure is logged.
"""

import json
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from datetime import datetime
from typing import Any
from uuid import UUID

from sqlalchemy import inspect

from script.backend.exceptions import CacheOperationError
from script.backend.logs import logger
from script.backend.repository.cache.manage import CacheManager
from script.backend.repository.database.base import Base
from script.backend.repository.database.manage import Database

TTL = 70


def _encode_value(value: Any) -> Any:
    if isinstance(value, datetime):
        return {"__datetime__": value.isoformat()}
    if isinstance(value, UUID):
        return {"__uuid__": str(value)}
    raise TypeError(f"Cannot cache a value of type {type(value).__name__}")


def _decode_object(data: dict[str, Any]) -> Any:
    if "__datetime__" in data:
        return datetime.fromisoformat(data["__datetime__"])
    if "__uuid__" in data:
        return UUID(data["__uuid__"])
    return data


@dataclass(frozen=True)
class TableSpec:
    """What the cache-aside needs to know about a table.

    It is passed explicitly to the helpers (and not kept as a class attribute)
    so several table classes can be combined in one class without clashing.
    """

    model: type[Base]
    alt_fields: tuple[str, ...] = ()
    lower_fields: tuple[str, ...] = ()

    @property
    def table(self) -> str:
        return self.model.__tablename__

    @property
    def primary_key(self) -> str:
        return inspect(self.model).primary_key[0].key


class AsideBase:
    def __init__(self, cache: CacheManager, database: Database) -> None:
        self.cache = cache
        self.database = database

    # ----- records and keys -----

    @staticmethod
    def _to_record(spec: TableSpec, item: Base) -> dict[str, Any]:
        return {column.key: getattr(item, column.key) for column in inspect(spec.model).column_attrs}

    @staticmethod
    def _key(spec: TableSpec, field: str, value: Any) -> str:
        text = str(value).lower() if field in spec.lower_fields else str(value)
        return f"{spec.table}:{field}:{text}"

    def _keys(self, spec: TableSpec, record: dict[str, Any]) -> list[str]:
        fields = (spec.primary_key, *spec.alt_fields)
        return [self._key(spec, field, record[field]) for field in fields if record.get(field) is not None]

    # ----- cache (never raises) -----

    async def _cache_get(self, spec: TableSpec, key: str) -> dict[str, Any] | None:
        try:
            text = await self.cache.operations.get_key(key)
        except CacheOperationError:
            logger.warning(f"Cache read failed for {spec.table}; using the database")
            return None
        return None if text is None else json.loads(text, object_hook=_decode_object)

    async def _cache_set(self, spec: TableSpec, record: dict[str, Any]) -> None:
        text = json.dumps(record, default=_encode_value)
        try:
            for key in self._keys(spec, record):
                await self.cache.operations.set_key(key, text, ex=TTL)
        except CacheOperationError:
            logger.warning(f"Cache write failed for {spec.table}; record not cached")

    async def _cache_delete(self, spec: TableSpec, *records: dict[str, Any] | None) -> None:
        keys = {key for record in records if record for key in self._keys(spec, record)}
        if not keys:
            return
        try:
            await self.cache.operations.delete_keys(*keys)
        except CacheOperationError:
            logger.error(f"Cache invalidation failed for {spec.table}; data may be stale up to {TTL}s")

    # ----- operations -----

    async def _create(
        self, spec: TableSpec, create: Callable[[dict[str, Any]], Awaitable[Base]], data: dict[str, Any]
    ) -> dict[str, Any]:
        record = self._to_record(spec, await create(data))
        await self._cache_set(spec, record)
        return record

    async def _get(
        self, spec: TableSpec, field: str, value: Any, read: Callable[[Any], Awaitable[Base | None]]
    ) -> dict[str, Any] | None:
        record = await self._cache_get(spec, self._key(spec, field, value))
        if record is not None:
            logger.info(f"Cache hit in {spec.table}")
            return record

        logger.info(f"Cache miss in {spec.table}")
        item = await read(value)
        if item is None:
            return None
        record = self._to_record(spec, item)
        await self._cache_set(spec, record)
        return record

    async def _list(
        self, spec: TableSpec, read: Callable[..., Awaitable[list[Base]]], *args: Any, **kwargs: Any
    ) -> list[dict[str, Any]]:
        """Lists straight from the database: a list has no single key to cache."""
        return [self._to_record(spec, item) for item in await read(*args, **kwargs)]

    async def _update(
        self,
        spec: TableSpec,
        record_id: Any,
        data: dict[str, Any],
        read: Callable[[Any], Awaitable[Base | None]],
        update: Callable[[Any, dict[str, Any]], Awaitable[Base | None]],
    ) -> dict[str, Any] | None:
        old = await read(record_id)
        if old is None:
            return None
        item = await update(record_id, data)
        if item is None:
            return None
        record = self._to_record(spec, item)
        await self._cache_delete(spec, self._to_record(spec, old), record)
        return record

    async def _delete(
        self,
        spec: TableSpec,
        record_id: Any,
        read: Callable[[Any], Awaitable[Base | None]],
        delete: Callable[[Any], Awaitable[bool]],
    ) -> bool:
        old = await read(record_id)
        deleted = await delete(record_id)
        if deleted and old is not None:
            await self._cache_delete(spec, self._to_record(spec, old))
        return deleted
