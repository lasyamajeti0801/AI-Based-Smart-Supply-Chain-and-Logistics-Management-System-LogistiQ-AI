"""HTTP security header middleware adding CSP, Referrer-Policy, and Permissions-Policy."""

from __future__ import annotations

from django.http import HttpRequest, HttpResponse


class SecurityHeadersMiddleware:
    """Attach hardened response security headers to every HTTP response."""

    def __init__(self, get_response) -> None:
        self.get_response = get_response

    def __call__(self, request: HttpRequest) -> HttpResponse:
        response = self.get_response(request)
        response.setdefault(
            "Content-Security-Policy",
            "default-src 'self'; img-src 'self' data: https:; style-src 'self' 'unsafe-inline'; frame-ancestors 'none';",
        )
        response.setdefault("X-Content-Type-Options", "nosniff")
        response.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
        response.setdefault("Permissions-Policy", "geolocation=(self), microphone=(), camera=()")
        response.setdefault("X-Frame-Options", "DENY")
        return response
