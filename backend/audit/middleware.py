"""Audit helper and middleware capturing sensitive API mutations and auth events."""

from __future__ import annotations

from accounts.models import User
from django.http import HttpRequest, HttpResponse
from organizations.models import Organization

from audit.models import AuditLog

AUDITED_METHODS = {"POST", "PUT", "PATCH", "DELETE"}
SENSITIVE_PREFIXES = (
    "/api/auth/",
    "/api/organizations/",
    "/api/procurement/",
    "/api/orders/",
    "/api/inventory/",
    "/api/suppliers/",
    "/api/deliveries/",
    "/api/fleet/",
)


def _client_ip(request: HttpRequest) -> str | None:
    forwarded = request.META.get("HTTP_X_FORWARDED_FOR")
    if forwarded:
        return forwarded.split(",")[0].strip()
    return request.META.get("REMOTE_ADDR")


def record_audit_event(
    *,
    organization: Organization | None,
    actor: User | None,
    action: str,
    resource_path: str,
    http_method: str = "",
    status_code: int = 200,
    ip_address: str | None = None,
    metadata: dict | None = None,
) -> AuditLog:
    return AuditLog.objects.create(
        organization=organization,
        actor=actor if (actor and getattr(actor, "is_authenticated", False)) else None,
        actor_email=getattr(actor, "email", "") if actor else "",
        action=action,
        resource_path=resource_path[:255],
        http_method=http_method[:12],
        status_code=status_code,
        ip_address=ip_address,
        metadata=metadata or {},
    )


class AuditLogMiddleware:
    """Capture mutating API operations on sensitive endpoints."""

    def __init__(self, get_response) -> None:
        self.get_response = get_response

    def __call__(self, request: HttpRequest) -> HttpResponse:
        response = self.get_response(request)
        path = request.path or ""
        if (
            request.method in AUDITED_METHODS
            and path.startswith("/api/")
            and any(path.startswith(p) for p in SENSITIVE_PREFIXES)
        ):
            user = getattr(request, "user", None)
            org = getattr(user, "organization", None) if (user and user.is_authenticated) else None
            record_audit_event(
                organization=org,
                actor=user if (user and user.is_authenticated) else None,
                action=f"{request.method}:{path.rstrip('/').split('/')[-1] or 'api'}",
                resource_path=path,
                http_method=request.method,
                status_code=response.status_code,
                ip_address=_client_ip(request),
            )
        return response
