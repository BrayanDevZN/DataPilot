"""Single entry point for connection, operations and migrations."""

from script.backend.logs import logger
from script.backend.repository.database.connection.manage import MakeConnect
from script.backend.repository.database.migrate import Migrate
from script.backend.repository.database.operations.manage import Operations
from script.backend.repository.database.url import get_url


class Database(MakeConnect, Operations, Migrate):
    def __init__(self, url: str | None = None) -> None:
        self._url = get_url(url)

    async def get_connection(self) -> None:
        logger.info("Connecting to the database")
        MakeConnect.__init__(self, self._url)
        engine = await self.get_engine()
        session_maker = self.get_session_maker()
        Operations.__init__(self, session_maker)
        Migrate.__init__(self, engine)
        await self.create_tables()
        logger.info("Database ready")
