import logging

logger = logging.getLogger(__name__)


LOG_LEVELS = {
    "debug": logging.DEBUG,
    "info": logging.INFO,
    "warning": logging.WARNING,
    "error": logging.ERROR,
    "critical": logging.CRITICAL
}


def generate_log(level: str) -> None:
    """
    Generate a simulated log message at the specified severity level.

    Args:
        level (str): Log severity level (debug, info, warning, error, critical).

    Raises:
        KeyError: If the specified log level is not supported.
    """

    level = level.lower()

    if (level not in LOG_LEVELS):
        logger.error("Invalid log level: %s", level)
        return

    log_level = LOG_LEVELS[level]
    logger.log(
        log_level,
        "Simulated log message"
    )
