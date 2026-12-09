"""Runs a read-only SQL query on an external PostgreSQL database and returns its rows."""

import json

import sqlglot
from sqlalchemy import text
from sqlalchemy.engine import make_url
from sqlalchemy.ext.asyncio import create_async_engine

from script.backend.exceptions import IngestionError
from script.backend.ingestion.read import Snapshot
from script.backend.logs import logger

MAX_ROWS = 50_000
DRIVER = "postgresql+asyncpg"
CONNECT_TIMEOUT = 10
STATEMENT_TIMEOUT_MS = 15_000
FORBIDDEN = {
    "insert", "update", "delete", "create", "drop", "alter", "merge", "command",
    "transaction", "grant", "revoke", "copy", "truncate",
}


class SQLQueryTool:
    @staticmethod
    def validate_query(query: str) -> str:
        """The query without the final ';'; raises IngestionError unless it is one read-only SELECT."""
        query = str(query or "").strip()
        if not query:
            raise IngestionError("The SQL query is required")
        try:
            statements = [item for item in sqlglot.parse(query, read="postgres") if item is not None]
        except Exception as error:
            raise IngestionError("The SQL query is not valid PostgreSQL") from error
        if len(statements) != 1:
            raise IngestionError("Only one SQL statement is allowed")

        keys = {str(getattr(node, "key", "")).lower() for node in statements[0].walk()}
        if keys & FORBIDDEN:
            raise IngestionError("Only read-only SQL queries are allowed")
        if "select" not in keys:
            raise IngestionError("The SQL query must read data with SELECT")
        return query.rstrip(";")

    @staticmethod
    def validate_database_url(database_url: str) -> str:
        """The url, which must be postgresql+asyncpg://user[:password]@host[:port]/database."""
        try:
            url = make_url(str(database_url).strip())
        except Exception as error:
            raise IngestionError("The database URL is not valid") from error
        if url.drivername != DRIVER:
            raise IngestionError(f"The database URL must start with {DRIVER}://")
        if not url.host or not url.database or not url.username:
            raise IngestionError("The database URL needs host, database and username")
        return str(database_url).strip()

    async def execute(self, database_url: str, query: str) -> Snapshot:
        """Raises IngestionError for a bad url or query, and for a database that fails or answers too much."""
        database_url = self.validate_database_url(database_url)
        query = self.validate_query(query)

        engine = create_async_engine(database_url, connect_args={"timeout": CONNECT_TIMEOUT})
        try:
            async with engine.connect() as connection:
                async with connection.begin():
                    await connection.execute(text("SET TRANSACTION READ ONLY"))
                    await connection.execute(text(f"SET LOCAL statement_timeout = '{STATEMENT_TIMEOUT_MS}ms'"))
                    result = await connection.execute(text(query))
                    records = result.mappings().fetchmany(MAX_ROWS + 1)
                    columns = len(result.keys()) if result.returns_rows else 0
        except Exception as error:
            # the message of a database error can carry the host and the user: log the type only
            logger.error(f"The external database query failed ({type(error).__name__})")
            raise IngestionError("Could not run the query on the database; check the connection and the query") from error
        finally:
            await engine.dispose()

        if len(records) > MAX_ROWS:
            raise IngestionError(f"The query returns more than {MAX_ROWS} rows")
        rows = json.loads(json.dumps([dict(record) for record in records], default=str, ensure_ascii=False))
        logger.info(f"External query ran ({len(rows)} rows)")
        return Snapshot(rows=rows, row_count=len(rows), column_count=columns)
