"""Structured logging — one place to configure, used everywhere."""
import logging
import sys
from app.core.config import settings


def configure_logging() -> None:
    level = logging.DEBUG if settings.APP_DEBUG else logging.INFO
    fmt = "%(asctime)s | %(levelname)-7s | %(name)-25s | %(message)s"
    logging.basicConfig(level=level, format=fmt, stream=sys.stdout)
    # Silence noisy loggers
    logging.getLogger("uvicorn.access").setLevel(logging.WARNING)
    logging.getLogger("sqlalchemy.engine").setLevel(logging.WARNING)


def get_logger(name: str) -> logging.Logger:
    return logging.getLogger(name)
