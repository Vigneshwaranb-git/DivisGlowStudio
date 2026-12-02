from celery import Celery
from celery.schedules import crontab

from app.core.config import get_settings

settings = get_settings()

celery_app = Celery("dgs", broker=settings.redis_url, backend=None, include=["app.workers.tasks"])
celery_app.conf.update(
    timezone="Asia/Kolkata",
    enable_utc=True,
    task_acks_late=True,
    worker_prefetch_multiplier=1,
    task_ignore_result=True,
    broker_connection_retry_on_startup=True,
    beat_schedule={
        "notify-dispatch": {"task": "notify.dispatch", "schedule": crontab()},
        "notify-daily": {"task": "notify.daily", "schedule": crontab(minute=0, hour=8)},
        # Latest 12 posts, every 6 hours (spec 4.1 item 8).
        "instagram-sync": {"task": "instagram.sync", "schedule": crontab(minute=0, hour="*/6")},
        # Cheap daily check; only calls Instagram when the token is within 20 days of expiry.
        "instagram-token-refresh": {
            "task": "instagram.refresh_token",
            "schedule": crontab(minute=30, hour=3),
        },
    },
)
