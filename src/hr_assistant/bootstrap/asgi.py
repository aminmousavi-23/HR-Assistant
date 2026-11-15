"""ASGI entrypoint.

Run with:
    uvicorn hr_assistant.bootstrap.asgi:create_application --factory --reload
"""

import structlog
from fastapi import FastAPI

from hr_assistant import __version__
from hr_assistant.bootstrap.container import build_container
from hr_assistant.config.logging import configure_logging_from
from hr_assistant.config.settings import get_settings
from hr_assistant.interface.api.app import create_app


def create_application() -> FastAPI:
    settings = get_settings()
    configure_logging_from(settings)
    container = build_container(settings)
    structlog.get_logger(__name__).info("application.created", version=__version__)
    return create_app(
        settings=container.settings,
        check_readiness=container.check_readiness,
        shutdown_callbacks=container.shutdown_callbacks,
    )
