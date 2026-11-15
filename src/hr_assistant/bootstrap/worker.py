"""Worker entrypoint.

Run with:
    taskiq worker hr_assistant.bootstrap.worker:broker
"""

from hr_assistant.config.logging import configure_logging_from
from hr_assistant.config.settings import get_settings
from hr_assistant.infrastructure.queue.broker import build_broker
from hr_assistant.interface.worker.tasks import register_tasks

settings = get_settings()
configure_logging_from(settings)

broker = build_broker(redis_url=settings.redis_url.get_secret_value())
tasks = register_tasks(broker)
