from celery import Celery
from celery.schedules import crontab

from app.core.config import get_settings

settings = get_settings()
celery_app = Celery("lms", broker=settings.redis_url, backend=settings.redis_url)
celery_app.conf.update(
    task_track_started=True,
    task_acks_late=True,
    broker_connection_retry_on_startup=True,
    beat_schedule={
        "daily-overdue": {"task": "app.tasks.jobs.daily_overdue", "schedule": crontab(hour=1, minute=0)},
        "due-reminders": {"task": "app.tasks.jobs.due_reminders", "schedule": crontab(hour=8, minute=0)},
        "expire-reservations": {"task": "app.tasks.jobs.expire_holds", "schedule": crontab(minute="*/30")},
    },
)

import app.tasks.jobs  # noqa: E402,F401
