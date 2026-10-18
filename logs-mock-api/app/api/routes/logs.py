from enum import Enum

from fastapi import APIRouter
import logging
import app.services.log_service

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/logs", tags=["Logs"])

LOG_LEVELS = {
    "debug": logging.DEBUG,
    "info": logging.INFO,
    "warning": logging.WARNING,
    "error": logging.ERROR,
    "critical": logging.CRITICAL
}

@router.get("/")
def get_logs():
    logger.info("Logs endpoint called")


@router.post("/{level}")
def create_log(level: str):
    app.services.log_service.generate_log(level)
