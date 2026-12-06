"""Configuration Celery + Redis pour la publication differee et l'analytics periodique."""
from celery import Celery
from celery.schedules import crontab

from app.config import settings

celery_app = Celery(
    "social_ai",
    broker=settings.redis_url,
    backend=settings.redis_url,
    include=["app.tasks"],
)

celery_app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone="UTC",
    enable_utc=True,
    beat_schedule={
        "collect-analytics-every-hour": {
            "task": "app.tasks.collect_analytics_periodic_task",
            "schedule": crontab(minute=0),
        },
    },
)
