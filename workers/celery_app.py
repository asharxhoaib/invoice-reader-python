"""Celery application (Redis broker + result backend)."""

from __future__ import annotations

from celery import Celery

from src.core.config import settings

celery = Celery(
    "invoice_reader",
    broker=settings.celery_broker_url,
    backend=settings.celery_result_backend,
    include=["workers.tasks"],
)

celery.conf.update(
    task_serializer="json",
    result_serializer="json",
    accept_content=["json"],
    task_track_started=True,
    task_acks_late=True,
    worker_prefetch_multiplier=1,
    result_expires=3600,
)
