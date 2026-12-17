"""Centralized REST exception formatting for LogistiQ AI."""

from __future__ import annotations

from typing import Any

from rest_framework.response import Response
from rest_framework.views import exception_handler


def custom_exception_handler(exc: Exception, context: dict[str, Any]) -> Response | None:
    """Wrap DRF errors in a consistent JSON envelope."""
    response = exception_handler(exc, context)
    if response is None:
        return None
    response.data = {
        "success": False,
        "status_code": response.status_code,
        "errors": response.data,
    }
    return response
