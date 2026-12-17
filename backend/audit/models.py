"""Immutable security audit log model."""

from __future__ import annotations

import uuid

from django.conf import settings
from django.db import models
from organizations.models import Organization


class AuditLog(models.Model):
    """Append-only record of sensitive mutations, auth events, and admin actions."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    organization = models.ForeignKey(
        Organization,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="audit_logs",
    )
    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="audit_events",
    )
    actor_email = models.CharField(max_length=255, blank=True, default="")
    action = models.CharField(max_length=80, db_index=True)
    resource_path = models.CharField(max_length=255)
    http_method = models.CharField(max_length=12, blank=True, default="")
    status_code = models.PositiveSmallIntegerField(default=200)
    ip_address = models.GenericIPAddressField(null=True, blank=True)
    metadata = models.JSONField(default=dict, blank=True)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["organization", "created_at"]),
        ]
