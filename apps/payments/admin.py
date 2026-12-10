"""Admin for M-Pesa payments and payouts. Rows are read-only: they change
only through services. Staff can record a withdrawal they sent by hand
(manual mode): enter the M-Pesa receipt number and save. A failed
withdrawal needs no action: its money is back in the user's available
balance and they can withdraw again. Balances are in the Wallet ledger."""
from django import forms
from django.contrib import admin, messages

from . import services
from .models import Payment, Payout


@admin.register(Payment)
class PaymentAdmin(admin.ModelAdmin):
    list_display = ["created_at", "transaction", "payer", "amount", "status", "provider", "mpesa_receipt"]
    list_filter = ["status", "provider"]
    search_fields = ["transaction__reference", "mpesa_receipt", "checkout_request_id", "payer__email"]
    readonly_fields = [f.name for f in Payment._meta.fields]

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


class PayoutForm(forms.ModelForm):
    manual_receipt = forms.CharField(
        required=False, max_length=32, label="M-Pesa receipt (manual payout)",
        help_text="Only for a pending withdrawal you have sent by hand: enter the M-Pesa receipt number "
                  "and save to record it as sent.",
    )

    class Meta:
        model = Payout
        fields = []


@admin.register(Payout)
class PayoutAdmin(admin.ModelAdmin):
    form = PayoutForm
    list_display = ["created_at", "transaction", "kind", "recipient", "amount", "status", "provider", "mpesa_receipt"]
    list_filter = ["status", "kind", "provider"]
    search_fields = ["transaction__reference", "mpesa_receipt", "recipient__email"]
    readonly_fields = [f.name for f in Payout._meta.fields]
    fields = readonly_fields + ["manual_receipt"]

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False

    def save_model(self, request, obj, form, change):
        receipt = form.cleaned_data.get("manual_receipt", "").strip()
        if not receipt:
            return
        if obj.status != Payout.Status.PENDING or obj.kind != Payout.Kind.WITHDRAWAL:
            messages.error(request, "Only a pending withdrawal can be recorded as sent.")
            return
        services.finish_payout(obj, success=True, receipt=receipt, result_desc="Sent manually by staff.",
                               staff_user=request.user)
        messages.success(request, f"Recorded as sent with receipt {receipt}.")
