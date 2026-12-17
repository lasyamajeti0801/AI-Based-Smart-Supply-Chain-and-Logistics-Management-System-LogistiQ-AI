"""Django Channels WebSocket consumers for real-time shipment telemetry and status streaming."""

from __future__ import annotations

from urllib.parse import parse_qs

from accounts.models import User, UserRole
from channels.db import database_sync_to_async
from channels.generic.websocket import AsyncJsonWebsocketConsumer
from rest_framework_simplejwt.tokens import AccessToken

from shipments.models import Shipment


@database_sync_to_async
def _authorize_ws_user(token_str: str | None, tracking_number: str) -> tuple[bool, str]:
    if not token_str:
        return False, "Missing access token."
    try:
        token = AccessToken(token_str)
        user_id = token.get("user_id")
        user = User.objects.select_related("organization").filter(id=user_id, is_active=True).first()
        if user is None:
            return False, "User not found."
        shipment = Shipment.objects.filter(tracking_number=tracking_number).first()
        if shipment is None:
            return False, "Shipment not found."
        if user.role != UserRole.SUPER_ADMIN and user.organization_id != shipment.organization_id:
            return False, "Cross-organization WebSocket access denied."
        return True, ""
    except Exception:
        return False, "Invalid or expired token."


class ShipmentTrackingConsumer(AsyncJsonWebsocketConsumer):
    """Stream real-time checkpoint updates for a tenant-authorized tracking number."""

    async def connect(self) -> None:
        self.tracking_number = str(self.scope["url_route"]["kwargs"]["tracking_number"])
        self.group_name = f"shipment_{self.tracking_number}"

        user = self.scope.get("user")
        if user and getattr(user, "is_authenticated", False):
            allowed = await self._check_session_user(user, self.tracking_number)
        else:
            qs = parse_qs(self.scope.get("query_string", b"").decode("utf-8"))
            token = (qs.get("token") or [None])[0]
            allowed, _ = await _authorize_ws_user(token, self.tracking_number)

        if not allowed:
            await self.close(code=4003)
            return

        await self.channel_layer.group_add(self.group_name, self.channel_name)
        await self.accept()

    @database_sync_to_async
    def _check_session_user(self, user: User, tracking_number: str) -> bool:
        shipment = Shipment.objects.filter(tracking_number=tracking_number).first()
        if shipment is None:
            return False
        if user.role == UserRole.SUPER_ADMIN:
            return True
        return user.organization_id == shipment.organization_id

    async def disconnect(self, close_code: int) -> None:
        if hasattr(self, "group_name"):
            await self.channel_layer.group_discard(self.group_name, self.channel_name)

    async def shipment_update(self, event: dict) -> None:
        await self.send_json(event["payload"])
