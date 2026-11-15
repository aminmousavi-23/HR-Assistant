"""HTTP request/response schemas. They are deliberately separate from domain objects."""

from datetime import datetime
from typing import Literal, Self

from pydantic import BaseModel

from hr_assistant.application.health import HealthStatus, ReadinessReport


class LivenessResponse(BaseModel):
    status: Literal["up"] = "up"


class ProbeResultSchema(BaseModel):
    name: str
    status: HealthStatus
    latency_ms: float
    detail: str | None = None


class ReadinessResponse(BaseModel):
    status: HealthStatus
    checked_at: datetime
    probes: list[ProbeResultSchema]

    @classmethod
    def from_report(cls, report: ReadinessReport) -> Self:
        return cls(
            status=report.status,
            checked_at=report.checked_at,
            probes=[
                ProbeResultSchema(
                    name=probe.name,
                    status=probe.status,
                    latency_ms=round(probe.latency_ms, 2),
                    detail=probe.detail,
                )
                for probe in report.probes
            ],
        )
