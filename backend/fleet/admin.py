from django.contrib import admin

from fleet.models import Driver, FuelLog, MaintenanceRecord, Vehicle

admin.site.register(Vehicle)
admin.site.register(Driver)
admin.site.register(MaintenanceRecord)
admin.site.register(FuelLog)
