"""URL routing for product and category catalog APIs."""

from django.urls import include, path
from rest_framework.routers import DefaultRouter

from products.views import CategoryViewSet, ProductViewSet

router = DefaultRouter()
router.register("categories", CategoryViewSet, basename="product-category")
router.register("", ProductViewSet, basename="product")

urlpatterns = [
    path("", include(router.urls)),
]
