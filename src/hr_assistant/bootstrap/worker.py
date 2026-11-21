"""Worker entrypoint.

Run with:
    taskiq worker hr_assistant.bootstrap.worker:broker
"""

from hr_assistant.bootstrap.container import build_container
from hr_assistant.config.logging import configure_logging_from
from hr_assistant.config.settings import get_settings

settings = get_settings()
configure_logging_from(settings)

container = build_container(settings)
broker = container.broker
tasks = container.tasks
