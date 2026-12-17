from django.contrib import admin

from warehouses.models import BinAllocation, PickingTask, StorageLocation, Warehouse


@admin.register(Warehouse)
class WarehouseAdmin(admin.ModelAdmin):
    list_display = ("name", "code", "organization", "capacity", "occupied_units", "is_active")
    search_fields = ("name", "code", "city")


@admin.register(StorageLocation)
class StorageLocationAdmin(admin.ModelAdmin):
    list_display = ("bin_code", "warehouse", "zone", "max_capacity", "current_load")


@admin.register(BinAllocation)
class BinAllocationAdmin(admin.ModelAdmin):
    list_display = ("location", "product", "quantity", "allocated_at")


@admin.register(PickingTask)
class PickingTaskAdmin(admin.ModelAdmin):
    list_display = ("order_reference", "warehouse", "status", "assigned_to", "created_at")
