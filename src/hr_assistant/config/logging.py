import io
import logging
import sys
from collections.abc import Mapping
from typing import TextIO

import structlog
from structlog.types import EventDict, Processor, WrappedLogger

from hr_assistant.config.settings import LogFormat, Settings


class _ManagedHandler(logging.StreamHandler[TextIO]):
    """Marker subclass so reconfiguring replaces only our own handler."""


def _static_fields(fields: Mapping[str, str]) -> Processor:
    def add_fields(_logger: WrappedLogger, _method: str, event_dict: EventDict) -> EventDict:
        for key, value in fields.items():
            event_dict.setdefault(key, value)
        return event_dict

    return add_fields


def _ensure_utf8(stream: TextIO) -> None:
    """Windows consoles/pipes may default to a legacy code page and choke on Persian text."""
    if isinstance(stream, io.TextIOWrapper) and stream.encoding.lower().replace("-", "") != "utf8":
        stream.reconfigure(encoding="utf-8", errors="replace")


def configure_logging(
    *,
    level: str,
    json_logs: bool,
    static_fields: Mapping[str, str] | None = None,
) -> None:
    """Route both structlog and stdlib logging through one structured pipeline.

    Safe to call more than once: only the handler installed by this function is replaced.
    """
    shared: list[Processor] = [
        structlog.contextvars.merge_contextvars,
        structlog.stdlib.add_log_level,
        structlog.stdlib.add_logger_name,
        structlog.processors.TimeStamper(fmt="iso", utc=True),
        structlog.processors.StackInfoRenderer(),
        _static_fields(static_fields or {}),
    ]
    renderer: Processor
    if json_logs:
        shared.append(structlog.processors.format_exc_info)
        # ensure_ascii=False keeps Persian text readable in logs instead of \uXXXX escapes.
        renderer = structlog.processors.JSONRenderer(ensure_ascii=False)
    else:
        renderer = structlog.dev.ConsoleRenderer()

    structlog.configure(
        processors=[*shared, structlog.stdlib.ProcessorFormatter.wrap_for_formatter],
        logger_factory=structlog.stdlib.LoggerFactory(),
        wrapper_class=structlog.stdlib.BoundLogger,
        cache_logger_on_first_use=True,
    )

    _ensure_utf8(sys.stdout)
    handler = _ManagedHandler(sys.stdout)
    handler.setFormatter(
        structlog.stdlib.ProcessorFormatter(
            foreign_pre_chain=shared,
            processors=[
                structlog.stdlib.ProcessorFormatter.remove_processors_meta,
                renderer,
            ],
        )
    )

    root = logging.getLogger()
    for existing in [h for h in root.handlers if isinstance(h, _ManagedHandler)]:
        root.removeHandler(existing)
    root.addHandler(handler)
    root.setLevel(level)


def configure_logging_from(settings: Settings) -> None:
    """Configure logging from application settings (used by every process entrypoint)."""
    configure_logging(
        level=settings.log_level,
        json_logs=settings.log_format is LogFormat.JSON,
        static_fields={
            "service": settings.service_name,
            "environment": settings.environment.value,
        },
    )
