from django.contrib import admin

from inventory.models import InventoryItem, LowStockAlert, StockMovement


@admin.register(InventoryItem)
class InventoryItemAdmin(admin.ModelAdmin):
    list_display = ("product", "warehouse_code", "organization", "quantity", "reserved_quantity", "reorder_level")
    search_fields = ("product__sku", "product__name", "warehouse_code")


@admin.register(StockMovement)
class StockMovementAdmin(admin.ModelAdmin):
    list_display = ("inventory_item", "movement_type", "quantity_delta", "previous_quantity", "new_quantity", "created_at")
    list_filter = ("movement_type",)


@admin.register(LowStockAlert)
class LowStockAlertAdmin(admin.ModelAdmin):
    list_display = ("inventory_item", "severity", "current_available", "reorder_level", "is_resolved")
    list_filter = ("severity", "is_resolved")
