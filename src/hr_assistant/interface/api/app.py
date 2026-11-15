from collections.abc import AsyncIterator, Awaitable, Callable, Sequence
from contextlib import asynccontextmanager

import structlog
from fastapi import FastAPI

from hr_assistant import __version__
from hr_assistant.application.use_cases.check_readiness import CheckReadiness
from hr_assistant.config.settings import Settings
from hr_assistant.interface.api.routers.health import build_health_router

ShutdownCallback = Callable[[], Awaitable[None]]


def create_app(
    *,
    settings: Settings,
    check_readiness: CheckReadiness,
    shutdown_callbacks: Sequence[ShutdownCallback] = (),
) -> FastAPI:
    """Assemble the FastAPI application from already-built use cases.

    `shutdown_callbacks` close pooled connections when the server stops. A failing callback
    is logged and does not prevent the others from running.
    """
    logger = structlog.get_logger(__name__)

    @asynccontextmanager
    async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
        try:
            yield
        finally:
            for callback in shutdown_callbacks:
                try:
                    await callback()
                except Exception:
                    logger.exception("shutdown.callback_failed")

    app = FastAPI(title=settings.service_name, version=__version__, lifespan=lifespan)
    app.include_router(build_health_router(check_readiness))
    return app
