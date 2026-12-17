"""URL routing for organizations API."""

from django.urls import include, path
from rest_framework.routers import DefaultRouter

from organizations.views import OrganizationViewSet

router = DefaultRouter()
router.register("", OrganizationViewSet, basename="organization")

urlpatterns = [
    path("", include(router.urls)),
]
