"""Admin for the escrow ledger. Rows are read-only: money records change only
through services.py. Staff can:
  * record a payout they sent by hand (enter the M-Pesa receipt number);
  * send failed payouts again.
"""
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
        help_text="Only for a pending payout you have sent by hand: enter the M-Pesa receipt number "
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
    actions = ["send_again"]

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False

    def save_model(self, request, obj, form, change):
        receipt = form.cleaned_data.get("manual_receipt", "").strip()
        if not receipt:
            return
        if obj.status != Payout.Status.PENDING:
            messages.error(request, "Only a pending payout can be recorded as sent.")
            return
        services.finish_payout(obj, success=True, receipt=receipt, result_desc="Sent manually by staff.",
                               staff_user=request.user)
        messages.success(request, f"Recorded as sent with receipt {receipt}.")

    @admin.action(description="Send the selected failed payouts again")
    def send_again(self, request, queryset):
        sent = 0
        for payout in queryset.filter(status=Payout.Status.FAILED):
            try:
                services.retry_payout(payout, request.user)
                sent += 1
            except services.PaymentError as error:
                messages.error(request, f"{payout}: {error}")
        messages.success(request, f"{sent} payout(s) queued again.")
