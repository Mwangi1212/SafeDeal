"""Admin for M-Pesa payments and payouts. Rows are read-only: they change
only through services. Staff can record a withdrawal they sent by hand
(manual mode): enter the M-Pesa receipt number and save. A failed
withdrawal needs no action: its money is back in the user's available
balance and they can withdraw again. Balances are in the Wallet ledger.

Reversals: on Payments, tick a payment, type the reason, choose "Reverse on
M-Pesa" and press Go. The money goes back to the number it came from. Only
money in the payer's available balance can be reversed (see
services.check_can_reverse)."""
from django import forms
from django.contrib import admin, messages
from django.contrib.admin.helpers import ActionForm
from django.utils.html import format_html

from . import services
from .models import Payment, Payout


class ReverseActionForm(ActionForm):
    reason = forms.CharField(required=False, max_length=200, label="Reason (for a reversal)")


@admin.register(Payment)
class PaymentAdmin(admin.ModelAdmin):
    action_form = ReverseActionForm
    actions = ["reverse_on_mpesa"]
    list_display = ["created_at", "transaction", "purpose", "payer", "amount", "status", "provider", "mpesa_receipt",
                    "can_reverse"]
    list_filter = ["status", "provider"]
    search_fields = ["transaction__reference", "mpesa_receipt", "checkout_request_id", "payer__email"]
    readonly_fields = [f.name for f in Payment._meta.fields] + ["can_reverse"]

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False

    @admin.display(description="Reversible?")
    def can_reverse(self, obj):
        problem = services.check_can_reverse(obj)
        return "Yes" if problem is None else format_html("No: {}", problem)

    @admin.action(description="Reverse on M-Pesa (send the money back to the payer)")
    def reverse_on_mpesa(self, request, queryset):
        reason = request.POST.get("reason", "").strip()
        for payment in queryset:
            try:
                payout = services.reverse_payment(payment, staff_user=request.user, reason=reason)
            except services.PaymentError as error:
                messages.error(request, f"{payment}: {error}")
                continue
            if payout.provider == "manual":
                messages.warning(request, f"{payment}: reversal recorded. Reverse it on the M-Pesa portal, then "
                                          "enter the receipt on the Payout to finish.")
            else:
                messages.success(request, f"{payment}: reversal {payout.get_status_display().lower()}.")


class PayoutForm(forms.ModelForm):
    manual_receipt = forms.CharField(
        required=False, max_length=32, label="M-Pesa receipt (manual payout)",
        help_text="Only for a pending withdrawal or reversal you have done by hand: enter the M-Pesa "
                  "receipt number and save to record it as done.",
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
        if obj.status != Payout.Status.PENDING or obj.kind not in (Payout.Kind.WITHDRAWAL, Payout.Kind.REVERSAL):
            messages.error(request, "Only a pending withdrawal or reversal can be recorded as done.")
            return
        services.finish_payout(obj, success=True, receipt=receipt, result_desc="Sent manually by staff.",
                               staff_user=request.user)
        messages.success(request, f"Recorded as sent with receipt {receipt}.")
