"Junta todos os modulos"
from .cache.manage import CacheManager
from .database.manage import Database
from .aside.manage import Aside

class DatabaseManager:

    def __init__(self, url:str|None=None, redis_host:str|None=None, redis_port:str|None=None,
                 redis_password:str|None=None)->None:

        self.database = Database(url=url)
        self.cache = CacheManager(redis_host=redis_host, redis_port=redis_port, redis_password=redis_password)
        self.aside = Aside(database=self.database, cache=self.cache)


    async def get_connection(self) -> None:

        await self.database.get_connection()
        await self.database._test_connection()
        await self.cache.test_connection()

        



        