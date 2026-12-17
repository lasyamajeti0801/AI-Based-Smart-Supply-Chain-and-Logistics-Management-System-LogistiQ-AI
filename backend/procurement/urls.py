"""URL routing for procurement, purchase orders, receipts, and supplier invoices."""

from django.urls import include, path
from rest_framework.routers import DefaultRouter

from procurement.views import GoodsReceiptViewSet, PurchaseOrderViewSet, SupplierInvoiceViewSet

router = DefaultRouter()
router.register("purchase-orders", PurchaseOrderViewSet, basename="purchase-order")
router.register("receipts", GoodsReceiptViewSet, basename="goods-receipt")
router.register("invoices", SupplierInvoiceViewSet, basename="supplier-invoice")

urlpatterns = [
    path("", include(router.urls)),
]
