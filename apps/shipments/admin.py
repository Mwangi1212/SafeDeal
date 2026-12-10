from django.contrib import admin

from .models import Shipment


@admin.register(Shipment)
class ShipmentAdmin(admin.ModelAdmin):
    list_display = ["transaction", "method", "courier", "tracking_number", "dispatched_at", "delivered_at"]
    list_filter = ["method"]
    search_fields = ["transaction__reference", "tracking_number", "courier"]
    readonly_fields = [f.name for f in Shipment._meta.fields]

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False
