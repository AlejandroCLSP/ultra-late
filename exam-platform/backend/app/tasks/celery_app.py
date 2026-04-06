"""
app/tasks/celery_app.py — Celery application instance.

Configures the Celery app with Redis as broker and result backend.
All task modules must import `celery_app` from this module.
"""

from __future__ import annotations

from celery import Celery

from app.config import get_settings

settings = get_settings()

celery_app = Celery(
    "exam_platform",
    broker=settings.REDIS_URL,
    backend=settings.REDIS_URL,
    include=[
        "app.tasks.crawl_tasks",
        "app.tasks.batch_tasks",
        "app.tasks.extraction_tasks",
    ],
)

celery_app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone="UTC",
    enable_utc=True,
    task_track_started=True,
    task_acks_late=True,
    worker_prefetch_multiplier=1,
)

# Beat schedule: periodic crawls
# Updated by scheduler.py when board-specific intervals are configured
# IMPORTANT: "task" strings must match the name= parameter in @celery_app.task decorators.
# crawl_tasks.run_board_crawl -> name="app.tasks.crawl_tasks.run_board_crawl" (verified)
celery_app.conf.beat_schedule = {
    "aqa-full-crawl-weekly": {
        "task": "app.tasks.crawl_tasks.run_board_crawl",
        "schedule": 60 * 60 * 24 * 7,  # every 7 days
        "args": ("aqa", "full"),
    },
    "ocr-full-crawl-weekly": {
        "task": "app.tasks.crawl_tasks.run_board_crawl",
        "schedule": 60 * 60 * 24 * 7,
        "args": ("ocr", "full"),
    },
    "aqa-incremental-crawl-daily": {
        "task": "app.tasks.crawl_tasks.run_board_crawl",
        "schedule": 60 * 60 * 24,  # every 24 hours (scheduler adjusts to weekly off-season)
        "args": ("aqa", "incremental"),
    },
    "ocr-incremental-crawl-daily": {
        "task": "app.tasks.crawl_tasks.run_board_crawl",
        "schedule": 60 * 60 * 24,
        "args": ("ocr", "incremental"),
    },
}
