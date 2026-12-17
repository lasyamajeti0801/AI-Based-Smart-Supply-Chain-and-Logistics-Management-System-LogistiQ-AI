"""Organization (tenant) models."""

import uuid

from django.db import models
from django.utils.text import slugify


class Organization(models.Model):
    """Represents an isolated tenant organization on LogistiQ AI."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    name = models.CharField(max_length=200, unique=True)
    slug = models.SlugField(max_length=220, unique=True, blank=True)
    code = models.CharField(max_length=32, unique=True, blank=True)
    industry = models.CharField(max_length=120, default="Supply Chain & Logistics")
    timezone = models.CharField(max_length=64, default="UTC")
    currency = models.CharField(max_length=8, default="USD")
    is_active = models.BooleanField(default=True)
    settings = models.JSONField(default=dict, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["name"]

    def save(self, *args, **kwargs) -> None:
        if not self.slug:
            self.slug = slugify(self.name)
        if not self.code:
            self.code = f"ORG-{str(self.id)[:8].upper()}"
        super().save(*args, **kwargs)

    def __str__(self) -> str:
        return self.name
