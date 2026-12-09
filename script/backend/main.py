"Init aplication"
from .midlleware import Middleware
from .handles.routes import get_routes
from .lifespan import lifespan
from fastapi import FastAPI
from .logs import logger
from fastapi.middleware.cors import CORSMiddleware

app = FastAPI(lifespan=lifespan)

ROUTES = get_routes()
for name, router in ROUTES.items():

    logger.info(f"Creating route {name}...")

    app.include_router(router=router)

    logger.success("Created successfully")


logger.info("Creating midlleware...")

app.add_middleware(Middleware)

logger.success("Created successfully")



logger.info("Creating cors...")

requireds = app.state.settings.requireds

app.add_middleware(
        CORSMiddleware,
        allow_origins=[requireds["ORIGIN"]],
        allow_headers=["*"],
        allow_methods=["*"]
    )

logger.success("Created successfully")
