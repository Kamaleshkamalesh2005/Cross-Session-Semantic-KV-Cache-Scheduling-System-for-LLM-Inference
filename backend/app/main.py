"""FastAPI application entrypoint."""

from contextlib import asynccontextmanager
import logging
from typing import AsyncIterator

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.router import api_router
from app.core.config import Settings, get_settings
from app.core.exceptions import register_exception_handlers
from app.core.logging import configure_logging
from app.database.sqlite import init_db

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
    """Initialize logging and SQLite database on application startup."""
    settings = get_settings()
    configure_logging(settings.LOG_LEVEL)
    logger.info("Starting %s v%s (%s)", settings.APP_NAME, settings.APP_VERSION, settings.APP_ENV)
    init_db(settings.resolved_database_path)
    logger.info("SQLite database initialized at %s", settings.resolved_database_path)
    yield
    logger.info("Shutting down %s", settings.APP_NAME)


def create_app(settings: Settings | None = None) -> FastAPI:
    """Create and configure the FastAPI application instance."""
    resolved_settings = settings or get_settings()

    app = FastAPI(
        title=resolved_settings.APP_NAME,
        version=resolved_settings.APP_VERSION,
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=resolved_settings.cors_origins_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    register_exception_handlers(app)
    app.include_router(api_router, prefix=resolved_settings.API_PREFIX)

    @app.get("/", tags=["Root"])
    async def root() -> dict[str, str]:
        return {
            "app": resolved_settings.APP_NAME,
            "version": resolved_settings.APP_VERSION,
            "health_endpoint": f"{resolved_settings.API_PREFIX}/health",
        }

    return app


app = create_app()
