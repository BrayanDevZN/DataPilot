"Init app"
from contextlib import asynccontextmanager
from .config.module import Settings, get_templates
from .auth.module import Jwt, Hash
from .repository.manage import DatabaseManager
from .agents.manage import AgentManager
from fastapi import FastAPI
from .logs import logger


@asynccontextmanager
def lifespan(app: FastAPI):

    logger.info("Creating instances...")

    settings = Settings()
    OPTIONALS = ["JWT_SECRET","BASE_URL", "API_KEY", "MODEL", "TEMPERATURE"]
    settings.get_requireds(OPTIONALS)
    optionals = settings.optionals

    app.state.jwt = Jwt(sing=settings.optionals["JWT_SECRET"])
    app.state.hash = Hash()
    app.state.agent = AgentManager(base_url=optionals["BASE_URL"], api_key=optionals["API_KEY"], 
                                   model=optionals["MODEL"])
    
    



