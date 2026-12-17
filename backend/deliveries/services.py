"""Transactional services for delivery agent dispatch, status transitions, and POD."""

from __future__ import annotations

from accounts.models import User, UserRole
from django.db import transaction
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from deliveries.models import Delivery, DeliveryAssignment, DeliveryStatus, ProofOfDelivery

ALLOWED_TRANSITIONS: dict[str, set[str]] = {
    DeliveryStatus.SCHEDULED: {DeliveryStatus.ASSIGNED, DeliveryStatus.CANCELLED},
    DeliveryStatus.ASSIGNED: {DeliveryStatus.PICKED_UP, DeliveryStatus.FAILED, DeliveryStatus.CANCELLED},
    DeliveryStatus.PICKED_UP: {DeliveryStatus.IN_TRANSIT, DeliveryStatus.DELIVERED, DeliveryStatus.FAILED},
    DeliveryStatus.IN_TRANSIT: {DeliveryStatus.DELIVERED, DeliveryStatus.FAILED},
    DeliveryStatus.FAILED: {DeliveryStatus.SCHEDULED, DeliveryStatus.ASSIGNED, DeliveryStatus.CANCELLED},
    DeliveryStatus.DELIVERED: set(),
    DeliveryStatus.CANCELLED: set(),
}


@transaction.atomic
def assign_delivery_agent(
    *,
    delivery: Delivery,
    agent: User,
    assigned_by: User | None = None,
    vehicle_label: str = "",
    notes: str = "",
) -> DeliveryAssignment:
    """Assign a delivery agent inside the same organization and deactivate prior assignments."""
    if agent.organization_id != delivery.organization_id:
        raise ValidationError({"agent": "Agent must belong to the same organization as the delivery."})
    if agent.role not in {UserRole.DELIVERY_AGENT, UserRole.ORG_ADMIN, UserRole.WAREHOUSE_MANAGER}:
        raise ValidationError({"agent": "Selected user is not authorized for delivery execution."})
    if delivery.status in {DeliveryStatus.DELIVERED, DeliveryStatus.CANCELLED}:
        raise ValidationError({"detail": f"Cannot assign a delivery in {delivery.status} status."})

    DeliveryAssignment.objects.filter(delivery=delivery, is_active=True).update(is_active=False)
    assignment = DeliveryAssignment.objects.create(
        organization=delivery.organization,
        delivery=delivery,
        agent=agent,
        vehicle_label=vehicle_label,
        assigned_by=assigned_by,
        notes=notes,
        is_active=True,
    )
    delivery.status = DeliveryStatus.ASSIGNED
    delivery.save(update_fields=["status", "updated_at"])
    return assignment


@transaction.atomic
def transition_delivery_status(
    *,
    delivery: Delivery,
    new_status: str,
    notes: str = "",
) -> Delivery:
    """Advance delivery status enforcing valid workflow transitions."""
    if new_status not in DeliveryStatus.values:
        raise ValidationError({"status": f"Unsupported delivery status '{new_status}'."})
    allowed = ALLOWED_TRANSITIONS.get(delivery.status, set())
    if new_status not in allowed:
        raise ValidationError(
            {"status": f"Invalid transition from {delivery.status} to {new_status}."}
        )
    delivery.status = new_status
    if new_status == DeliveryStatus.DELIVERED and delivery.actual_delivered_at is None:
        delivery.actual_delivered_at = timezone.now()
    if notes:
        delivery.notes = f"{delivery.notes}\n{notes}".strip() if delivery.notes else notes
    delivery.save(update_fields=["status", "actual_delivered_at", "notes", "updated_at"])
    return delivery


@transaction.atomic
def capture_proof_of_delivery(
    *,
    delivery: Delivery,
    recipient_name: str,
    signature_code: str = "",
    delivered_by: User | None = None,
    photo_evidence=None,
    notes: str = "",
) -> ProofOfDelivery:
    """Capture Proof of Delivery and mark the delivery DELIVERED."""
    if delivery.status == DeliveryStatus.CANCELLED:
        raise ValidationError({"detail": "Cannot record Proof of Delivery for a cancelled delivery."})
    if hasattr(delivery, "proof_of_delivery"):
        raise ValidationError({"detail": "Proof of Delivery has already been recorded."})

    pod = ProofOfDelivery.objects.create(
        organization=delivery.organization,
        delivery=delivery,
        recipient_name=recipient_name,
        signature_code=signature_code,
        photo_evidence=photo_evidence,
        delivered_by=delivered_by,
        notes=notes,
    )
    delivery.status = DeliveryStatus.DELIVERED
    delivery.actual_delivered_at = timezone.now()
    delivery.save(update_fields=["status", "actual_delivered_at", "updated_at"])
    return pod
