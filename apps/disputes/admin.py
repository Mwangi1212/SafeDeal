"""Staff review of disputes.

Staff read the deal, the dispute and the thread, and at the bottom of the
page ("Review"):

  - give feedback: type in "Message" and save. Both sides see it in the
    dispute thread on the website and get a notification.
  - decide: refund the buyer (to their SafeDeal wallet, or straight back to
    the M-Pesa number they paid from), or release the payment to the seller.

Decisions go through services.py, so the deal's status rules, its timeline
and the notifications apply exactly as everywhere else. Nothing the buyer or
seller wrote can be edited here.
"""
from django import forms
from django.contrib import admin, messages
from django.urls import reverse
from django.utils.html import format_html

from apps.payments import services as payments
from apps.payments.models import Payment

from . import services
from .models import Dispute, DisputeMessage

DECISIONS = [
    ("", "— No decision (a message, if typed, is sent as feedback) —"),
    ("reply", "Send feedback / a message to both sides"),
    ("start_review", "Start review"),
    ("refund", "Resolve: refund the buyer to their SafeDeal wallet"),
    ("refund_reverse", "Resolve: refund the buyer and send it back to their M-Pesa"),
    ("release", "Resolve: release the payment to the seller"),
]
NEEDS_TEXT = {"reply", "refund", "refund_reverse", "release"}


def deal_payment(deal):
    """The buyer's successful payment for this deal (what a reversal sends back)."""
    return deal.payments.filter(purpose=Payment.Purpose.DEAL, status=Payment.Status.SUCCESS).order_by(
        "-completed_at", "-created_at").first()


class DisputeReviewForm(forms.ModelForm):
    decision = forms.ChoiceField(choices=DECISIONS, required=False)
    message = forms.CharField(
        required=False, widget=forms.Textarea(attrs={"rows": 4}), label="Message / feedback",
        help_text="Shown to the buyer and the seller in the dispute thread, and they are notified. "
                  "For a decision, explain why. The staff note below is never shown to them.",
    )

    class Meta:
        model = Dispute
        fields = ["staff_note"]

    def clean(self):
        data = super().clean()
        if data.get("decision") in NEEDS_TEXT and not data.get("message", "").strip():
            self.add_error("message", "Write the message or explanation for this decision.")
        return data


class MessageInline(admin.TabularInline):
    model = DisputeMessage
    extra = 0
    can_delete = False
    fields = ["created_at", "author_role", "author", "body"]
    readonly_fields = fields
    verbose_name_plural = "Message thread"

    def has_add_permission(self, request, obj=None):
        return False

    def has_change_permission(self, request, obj=None):
        return False


@admin.register(Dispute)
class DisputeAdmin(admin.ModelAdmin):
    form = DisputeReviewForm
    list_display = ["reference", "deal_link", "status", "reason", "opened_by_side", "created_at"]
    list_filter = ["status", "reason", "opened_by_side"]
    search_fields = ["reference", "transaction__reference", "transaction__title", "opened_by__email"]
    ordering = ["-created_at"]
    readonly_fields = [
        "reference", "deal_link", "deal_amount", "status", "opened_by", "opened_by_side", "reason",
        "description", "desired_outcome", "deal_status_at_opening", "buyer_payment", "resolution_note", "resolved_by",
        "resolved_at", "created_at", "updated_at",
    ]
    fieldsets = [
        ("Dispute", {"fields": ["reference", "status", "deal_link", "deal_amount", "deal_status_at_opening",
                                 "buyer_payment"]}),
        ("What the user said", {"fields": ["opened_by", "opened_by_side", "reason", "desired_outcome", "description"]}),
        ("Outcome", {"fields": ["resolution_note", "resolved_by", "resolved_at", "created_at", "updated_at"]}),
        ("Review", {"fields": ["decision", "message", "staff_note"]}),
    ]
    inlines = [MessageInline]

    def has_add_permission(self, request):
        return False  # disputes are opened by buyers and sellers

    def has_delete_permission(self, request, obj=None):
        return False

    @admin.display(description="Transaction")
    def deal_link(self, obj):
        url = reverse("admin:transactions_transaction_change", args=[obj.transaction_id])
        return format_html('<a href="{}">{}</a>', url, obj.transaction)

    @admin.display(description="Amount (KES)")
    def deal_amount(self, obj):
        return f"{obj.transaction.amount:,.2f}"

    @admin.display(description="Buyer's payment")
    def buyer_payment(self, obj):
        payment = deal_payment(obj.transaction)
        if payment is None:
            return "No successful payment found."
        how = payment.get_provider_display()
        receipt = f", receipt {payment.mpesa_receipt}" if payment.mpesa_receipt else ""
        url = reverse("admin:payments_payment_change", args=[payment.pk])
        return format_html('<a href="{}">KES {} by {}{}</a>', url, f"{payment.amount:,.0f}", how, receipt)

    def save_model(self, request, obj, form, change):
        obj.save(update_fields=["staff_note", "updated_at"])
        decision = form.cleaned_data.get("decision")
        text = form.cleaned_data.get("message", "").strip()
        if not decision and text:
            decision = "reply"  # a typed message is never silently dropped
        actions = {
            "reply": lambda: services.staff_message(obj, request.user, text),
            "start_review": lambda: services.start_review(obj, request.user),
            "refund": lambda: services.resolve(obj, request.user, refund=True, note=text),
            "refund_reverse": lambda: services.resolve(obj, request.user, refund=True, note=text),
            "release": lambda: services.resolve(obj, request.user, refund=False, note=text),
        }
        if not decision:
            return
        try:
            actions[decision]()
        except services.DisputeError as error:
            messages.error(request, f"Not applied: {error}")
            return
        obj.refresh_from_db()
        if decision == "reply":
            messages.success(request, "Message sent to the buyer and the seller.")
        else:
            messages.success(request, f"Done. Dispute status: {obj.get_status_display()}.")
        if decision == "refund_reverse":
            self.reverse_to_mpesa(request, obj, text)

    def reverse_to_mpesa(self, request, dispute, reason):
        """After a refund the money is in the buyer's wallet; send it on to M-Pesa."""
        payment = deal_payment(dispute.transaction)
        if payment is None:
            messages.warning(request, "Refunded to the buyer's wallet. No M-Pesa payment was found to reverse.")
            return
        try:
            payout = payments.reverse_payment(payment, staff_user=request.user,
                                              reason=f"Dispute {dispute.reference}: {reason}")
        except payments.PaymentError as error:
            messages.warning(request, f"Refunded to the buyer's wallet, but not reversed to M-Pesa: {error}")
            return
        if payout.provider == "manual":
            messages.warning(request, "Reversal recorded. Reverse it on the M-Pesa portal, then enter the "
                                      "receipt on the Payout to finish.")
        else:
            messages.success(request, f"Reversal to M-Pesa: {payout.get_status_display().lower()}.")
