import logging
import sys


def setup_logging():
    """
    Configure the application's global logging system.

    Enables all standard log levels (DEBUG and above), formats log
    messages with timestamp, severity, logger name, and message,
    and directs output to stdout.

    Replaces any existing root logging handlers.
    """
    logging.basicConfig(
        level=logging.DEBUG,
        format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
        handlers=[
            logging.StreamHandler(sys.stdout)
        ],
        force=True
    )
