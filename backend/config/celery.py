"""Celery application and Beat schedule configuration for LogistiQ AI."""

from __future__ import annotations

import os

from celery import Celery
from celery.schedules import crontab

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings.dev")

app = Celery("logistiq_ai")
app.config_from_object("django.conf:settings", namespace="CELERY")
app.autodiscover_tasks()

app.conf.beat_schedule = {
    "scan-low-stock-every-hour": {
        "task": "notifications.tasks.scan_low_stock_alerts_task",
        "schedule": crontab(minute=0),
    },
    "scan-delayed-shipments-every-15-min": {
        "task": "notifications.tasks.scan_delayed_shipments_task",
        "schedule": crontab(minute="*/15"),
    },
}
