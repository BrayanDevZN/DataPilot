"Init app"
from contextlib import asynccontextmanager
from .settings import Settings
from .sender.module import get_templates
from .auth.module import Jwt, Hash
from .repository.manage import DatabaseManager
from .agents.manage import AgentManager
from .sender.module import Sender
from .oauth.module import GoogleOAuth
from .session import SessionManager
from fastapi import FastAPI

from .logs import logger


@asynccontextmanager
async def lifespan(app: FastAPI):

    logger.info("Creating instances...")

    settings = Settings()
    OPTIONALS = ["JWT_SECRET","BASE_URL", "API_KEY", "MODEL", "TEMPERATURE",
                 "URL_DB", "REDIS_HOST", "REDIS_PORT", "REDIS_PASSWORD",
                 "COOKIE_SECURE", "COOKIE_SAMESITE", "GOOGLE_CLIENT_ID"]

    REQUIREDS = ["ORIGIN", "RATE_LIMIT", "GLOBAL_RATE_LIMIT", "SENDER_USER", "SENDER_PASSWORD"]
    
    settings.get_optionals(OPTIONALS)
    settings.get_requireds(REQUIREDS)

    requireds = settings.requireds

    app.state.settings = settings
    optionals = settings.optionals

    app.state.sender = Sender(user=requireds["SENDER_USER"],password=requireds["SENDER_PASSWORD"])

    app.state.jwt = Jwt(sing=settings.optionals["JWT_SECRET"])
    app.state.hash = Hash()
    app.state.google = GoogleOAuth(client_id=optionals["GOOGLE_CLIENT_ID"])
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

    logger.success("Created successfully")





  
    yield

    await app.state.agent.aclose()

    logger.success("Finish aplication")
    
    



