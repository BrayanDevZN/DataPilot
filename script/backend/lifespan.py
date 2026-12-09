"Init app"
from contextlib import asynccontextmanager
from .config.module import Settings, get_templates
from .auth.module import Jwt, Hash
from .repository.manage import DatabaseManager
from .agents.manage import AgentManager
from .handles.module import SessionManager
from fastapi import FastAPI
from .logs import logger


@asynccontextmanager
async def lifespan(app: FastAPI):

    logger.info("Creating instances...")

    settings = Settings()
    OPTIONALS = ["JWT_SECRET","BASE_URL", "API_KEY", "MODEL", "TEMPERATURE",
                 "URL_DB", "REDIS_HOST", "REDIS_PORT", "REDIS_PASSWORD",
                 "COOKIE_SECURE", "COOKIE_SAMESITE"]

    REQUIREDS = ["ORIGIN", "RATE_LIMIT", "GLOBAL_RATE_LIMIT"]
    
    settings.get_optionals(OPTIONALS)
    settings.get_requireds(REQUIREDS)

    app.state.settings = settings
    optionals = settings.optionals

    app.state.jwt = Jwt(sing=settings.optionals["JWT_SECRET"])
    app.state.hash = Hash()
    app.state.agent = AgentManager(base_url=optionals["BASE_URL"], api_key=optionals["API_KEY"], 
                                   model=optionals["MODEL"])


    app.state.templates = get_templates()

    db = DatabaseManager(url=optionals["URL_DB"], redis_host=optionals["REDIS_HOST"],
                                         redis_port=optionals["REDIS_PORT"], redis_password=optionals["REDIS_PASSWORD"])
    await db.get_connection()

    app.state.database = db
    app.state.sessions = SessionManager(
        app.state.jwt,
        db.cache,
        secure=(optionals["COOKIE_SECURE"] or "").strip().lower() in {"1", "true", "yes"},
        samesite=(optionals["COOKIE_SAMESITE"] or "lax").strip().lower(),
    )

    yield

    await app.state.agent.aclose()

    logger.success("Finish aplication")
    
    



