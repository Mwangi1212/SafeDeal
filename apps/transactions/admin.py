"""Staff view of deals. Read-only: a deal's terms and status change only
through services.py (so the rules and the timeline always apply). Staff
decide disputes in the Disputes admin and handle payouts in the Payouts
admin; this page shows everything about one deal in one place."""

from django.contrib import admin

from apps.payments.models import Payment, Payout

from .models import Transaction, TransactionEvent

HIDDEN = {"invite_token", "seller_invite_token"}  # working links: never shown, even to staff


class ReadOnlyInline(admin.TabularInline):
    extra = 0
    can_delete = False

    def get_readonly_fields(self, request, obj=None):
        return self.fields

    def has_add_permission(self, request, obj=None):
        return False


class EventInline(ReadOnlyInline):
    model = TransactionEvent
    fields = ["created_at", "action", "actor", "from_status", "to_status", "note"]


class PaymentInline(ReadOnlyInline):
    model = Payment
    fields = ["created_at", "payer", "amount", "status", "provider", "mpesa_receipt", "result_desc"]


class PayoutInline(ReadOnlyInline):
    model = Payout
    fields = ["created_at", "kind", "recipient", "amount", "status", "provider", "mpesa_receipt"]


@admin.register(Transaction)
class TransactionAdmin(admin.ModelAdmin):
    list_display = ["reference", "title", "amount", "status", "creator_side", "buyer", "seller", "created_at"]
    list_filter = ["status", "creator_side", "fee_payer"]
    search_fields = ["reference", "title", "buyer__email", "seller__email", "created_by__email"]
    ordering = ["-created_at"]
    inlines = [PaymentInline, PayoutInline, EventInline]
    exclude = sorted(HIDDEN)

    def get_readonly_fields(self, request, obj=None):
        return [f.name for f in self.model._meta.fields if f.name not in HIDDEN]

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False
