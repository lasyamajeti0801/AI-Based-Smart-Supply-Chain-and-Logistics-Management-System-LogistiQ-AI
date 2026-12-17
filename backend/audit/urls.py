from django.urls import include, path
from rest_framework.routers import DefaultRouter

from audit.views import AuditLogViewSet

router = DefaultRouter()
router.register("", AuditLogViewSet, basename="audit-log")

urlpatterns = [
    path("", include(router.urls)),
]
