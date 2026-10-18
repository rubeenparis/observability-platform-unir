import logging

from contextlib import asynccontextmanager
from fastapi import FastAPI

from app.api.router import api_router
from app.core.logging_config import setup_logging


logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Inicialización
    logger.info("Starting Mock API")

    yield

    # Finalización
    logger.info("Stopping Mock API")


def create_app() -> FastAPI:

    # Configurar logging
    setup_logging()

    # Crear aplicación
    app = FastAPI(
        title="Logs Mock API",
        description="Simulated API for generating logs of different levels",
        version="1.0.0",
        lifespan=lifespan
    )

    # Registrar endpoints
    app.include_router(
        api_router,
        prefix="/api/v1"
    )

    return app


app = create_app()
