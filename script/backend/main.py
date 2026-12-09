"Init aplication"
from .midlleware import Middleware
from .handles.module import get_routes, register_exception_handlers
from .lifespan import lifespan
from .settings import Settings
from fastapi import FastAPI
from .logs import logger
from fastapi.middleware.cors import CORSMiddleware

app = FastAPI(lifespan=lifespan)

register_exception_handlers(app)

ROUTES = get_routes()
for name, router in ROUTES.items():

    logger.info(f"Creating route {name}...")

    app.include_router(router=router)

    logger.success("Created successfully")


logger.info("Creating midlleware...")

app.add_middleware(Middleware)

logger.success("Created successfully")



logger.info("Creating cors...")

# The lifespan has not run yet when the app is built, so the origin is read here.
settings = Settings()
settings.get_requireds("ORIGIN")

app.add_middleware(
        CORSMiddleware,
        allow_origins=[settings.requireds["ORIGIN"]],
        allow_headers=["*"],
        allow_methods=["*"],
        allow_credentials=True
    )

logger.success("Created successfully")
