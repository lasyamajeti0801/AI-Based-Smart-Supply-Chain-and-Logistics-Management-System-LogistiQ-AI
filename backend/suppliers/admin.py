from django.contrib import admin

from suppliers.models import Supplier, SupplierContract, SupplierScorecard


@admin.register(Supplier)
class SupplierAdmin(admin.ModelAdmin):
    list_display = ("name", "code", "organization", "status", "lead_time_days", "reliability_score")
    search_fields = ("name", "code", "contact_email")


@admin.register(SupplierContract)
class SupplierContractAdmin(admin.ModelAdmin):
    list_display = ("contract_number", "supplier", "status", "start_date", "end_date")


@admin.register(SupplierScorecard)
class SupplierScorecardAdmin(admin.ModelAdmin):
    list_display = ("supplier", "period_label", "composite_score", "evaluated_at")
