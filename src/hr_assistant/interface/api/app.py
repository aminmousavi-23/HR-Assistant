from fastapi import FastAPI

from hr_assistant import __version__
from hr_assistant.application.use_cases.check_readiness import CheckReadiness
from hr_assistant.config.settings import Settings
from hr_assistant.interface.api.routers.health import build_health_router


def create_app(*, settings: Settings, check_readiness: CheckReadiness) -> FastAPI:
    """Assemble the FastAPI application from already-built use cases."""
    app = FastAPI(title=settings.service_name, version=__version__)
    app.include_router(build_health_router(check_readiness))
    return app
