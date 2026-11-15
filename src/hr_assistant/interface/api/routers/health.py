from fastapi import APIRouter, Response, status

from hr_assistant.application.health import HealthStatus
from hr_assistant.application.use_cases.check_readiness import CheckReadiness
from hr_assistant.interface.api.schemas import LivenessResponse, ReadinessResponse


def build_health_router(check_readiness: CheckReadiness) -> APIRouter:
    """Build the health router around an injected use case (explicit DI, easy to test)."""
    router = APIRouter(prefix="/health", tags=["health"])

    @router.get("/live", response_model=LivenessResponse, summary="Process is running")
    async def live() -> LivenessResponse:
        return LivenessResponse()

    @router.get(
        "/ready",
        response_model=ReadinessResponse,
        responses={status.HTTP_503_SERVICE_UNAVAILABLE: {"model": ReadinessResponse}},
        summary="Dependencies are reachable",
    )
    async def ready(response: Response) -> ReadinessResponse:
        report = await check_readiness.execute()
        if report.status is HealthStatus.DOWN:
            response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
        return ReadinessResponse.from_report(report)

    return router
