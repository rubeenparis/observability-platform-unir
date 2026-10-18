from fastapi import APIRouter
import logging

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/health", tags=["Health"])


@router.get("/")
def get_health():
    logger.info("Health check endpoint called")
    return {"status": "healthy"}
