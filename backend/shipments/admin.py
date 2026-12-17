from django.contrib import admin

from shipments.models import Shipment, ShipmentEvent

admin.site.register(Shipment)
admin.site.register(ShipmentEvent)
