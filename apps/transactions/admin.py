"""Staff view of deals. Read-only: a deal's terms and status change only
through services.py (so the rules and the timeline always apply). Staff
actions on deals (dispute decisions, refunds) arrive with later phases."""

from django.contrib import admin

from .models import Transaction, TransactionEvent


class EventInline(admin.TabularInline):
    model = TransactionEvent
    fields = ["created_at", "action", "actor", "from_status", "to_status", "note"]
    readonly_fields = fields
    extra = 0
    can_delete = False

    def has_add_permission(self, request, obj=None):
        return False


@admin.register(Transaction)
class TransactionAdmin(admin.ModelAdmin):
    list_display = ["reference", "title", "amount", "status", "creator_side", "buyer", "seller", "created_at"]
    list_filter = ["status", "creator_side", "fee_payer"]
    search_fields = ["reference", "title", "buyer__email", "seller__email", "created_by__email"]
    ordering = ["-created_at"]
    inlines = [EventInline]
    exclude = ["invite_token"]  # a working link: never shown, even to staff

    def get_readonly_fields(self, request, obj=None):
        return [f.name for f in self.model._meta.fields if f.name != "invite_token"]

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False
