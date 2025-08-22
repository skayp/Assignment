# logging_config.py
import sys
import json
from loguru import logger

# Remove default handlers to avoid duplicate logs
logger.remove()

# Add JSON structured logging
logger.add(
    sys.stdout,
    serialize=True,          # JSON output
    level="INFO",            # default log level
    enqueue=True,            # makes it multiprocess safe
    backtrace=True,          # better stacktraces
    diagnose=True,           # more detailed errors
)

# Optional: provide an adapter for structured fields
def get_logger(context=None):
    if context is None:
        context = {}
    return logger.bind(**context)

