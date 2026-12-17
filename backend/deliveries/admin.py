from django.contrib import admin

from deliveries.models import Delivery, DeliveryAssignment, ProofOfDelivery

admin.site.register(Delivery)
admin.site.register(DeliveryAssignment)
admin.site.register(ProofOfDelivery)
