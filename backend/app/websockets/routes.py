from celery import Celery
from app.config import settings


def make_celery():
    celery = Celery(
        "patchboard",
        broker=settings.REDIS_URL,
        backend=settings.REDIS_URL,
        include=["app.tasks.tasks"],
    )

    celery.conf.update(
        task_serializer="json",
        accept_content=["json"],
        result_serializer="json",
        timezone="Asia/Shanghai",
        enable_utc=True,
        task_track_started=True,
        task_time_limit=30 * 60,
        task_soft_time_limit=25 * 60,
        worker_prefetch_multiplier=1,
        worker_max_tasks_per_child=1000,
    )

    return celery


celery_app = make_celery()
