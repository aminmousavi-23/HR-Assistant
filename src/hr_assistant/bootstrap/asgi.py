"""ASGI entrypoint.

Run with:
    uvicorn hr_assistant.bootstrap.asgi:create_application --factory --reload
"""

import structlog
from fastapi import FastAPI

from hr_assistant import __version__
from hr_assistant.bootstrap.container import build_container
from hr_assistant.config.logging import configure_logging
from hr_assistant.config.settings import LogFormat, get_settings
from hr_assistant.interface.api.app import create_app


def create_application() -> FastAPI:
    settings = get_settings()
    configure_logging(
        level=settings.log_level,
        json_logs=settings.log_format is LogFormat.JSON,
        static_fields={
            "service": settings.service_name,
            "environment": settings.environment.value,
        },
    )
    container = build_container(settings)
    structlog.get_logger(__name__).info("application.created", version=__version__)
    return create_app(settings=container.settings, check_readiness=container.check_readiness)
