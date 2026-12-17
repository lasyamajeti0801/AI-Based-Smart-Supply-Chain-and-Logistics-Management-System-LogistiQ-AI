from django.urls import path

from shipments.consumers import ShipmentTrackingConsumer

websocket_urlpatterns = [
    path("ws/shipments/<str:tracking_number>/", ShipmentTrackingConsumer.as_asgi()),
]
