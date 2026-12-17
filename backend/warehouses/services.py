"""Transactional warehouse bin allocation services."""

from __future__ import annotations

from django.db import transaction
from organizations.models import Organization
from products.models import Product

from warehouses.models import BinAllocation, StorageLocation, Warehouse


class WarehouseCapacityExceededError(ValueError):
    """Raised when bin or warehouse load would exceed configured capacity."""


@transaction.atomic
def allocate_to_bin(
    *,
    organization: Organization,
    location: StorageLocation,
    product: Product,
    quantity: int,
) -> BinAllocation:
    """Atomically allocate product units into a shelf/bin and update load counters."""
    if quantity <= 0:
        raise ValueError("Allocation quantity must be positive.")

    loc = StorageLocation.objects.select_for_update().get(pk=location.pk)
    wh = Warehouse.objects.select_for_update().get(pk=loc.warehouse_id)

    if loc.current_load + quantity > loc.max_capacity:
        raise WarehouseCapacityExceededError(
            f"Bin {loc.bin_code} capacity exceeded ({loc.current_load + quantity}/{loc.max_capacity})."
        )
    if wh.occupied_units + quantity > wh.capacity:
        raise WarehouseCapacityExceededError(
            f"Warehouse {wh.code} capacity exceeded ({wh.occupied_units + quantity}/{wh.capacity})."
        )

    allocation, _ = BinAllocation.objects.select_for_update().get_or_create(
        organization=organization,
        location=loc,
        product=product,
        defaults={"quantity": 0},
    )
    allocation.quantity += quantity
    allocation.save(update_fields=["quantity", "allocated_at"])

    loc.current_load += quantity
    loc.save(update_fields=["current_load"])

    wh.occupied_units += quantity
    wh.save(update_fields=["occupied_units"])
    return allocation


@transaction.atomic
def release_from_bin(
    *,
    location: StorageLocation,
    product: Product,
    quantity: int,
) -> BinAllocation:
    """Release product units from a bin and decrement load counters."""
    if quantity <= 0:
        raise ValueError("Release quantity must be positive.")

    loc = StorageLocation.objects.select_for_update().get(pk=location.pk)
    wh = Warehouse.objects.select_for_update().get(pk=loc.warehouse_id)
    allocation = BinAllocation.objects.select_for_update().filter(
        location=loc, product=product
    ).first()
    if allocation is None or allocation.quantity < quantity:
        avail = allocation.quantity if allocation else 0
        raise WarehouseCapacityExceededError(
            f"Cannot release {quantity} units from {loc.bin_code}; allocated {avail}."
        )

    allocation.quantity -= quantity
    allocation.save(update_fields=["quantity", "allocated_at"])
    loc.current_load = max(loc.current_load - quantity, 0)
    loc.save(update_fields=["current_load"])
    wh.occupied_units = max(wh.occupied_units - quantity, 0)
    wh.save(update_fields=["occupied_units"])
    return allocation
