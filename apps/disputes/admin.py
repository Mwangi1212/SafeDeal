"""Staff review of disputes.

Staff read the deal, the dispute and the thread, can reply to both sides, and
decide at the bottom of the page: refund the buyer, or release the payment to
the seller. Decisions go through services.py, so the deal's status rules,
its timeline and the notifications apply exactly as everywhere else.
Nothing the buyer or seller wrote can be edited here.
"""
from django import forms
from django.contrib import admin, messages
from django.urls import reverse
from django.utils.html import format_html

from . import services
from .models import Dispute, DisputeMessage

DECISIONS = [
    ("", "— No decision (just save the staff note) —"),
    ("reply", "Send a message to both sides"),
    ("start_review", "Start review"),
    ("refund", "Resolve: refund the buyer (explanation required)"),
    ("release", "Resolve: release the payment to the seller (explanation required)"),
]
NEEDS_TEXT = {"reply", "refund", "release"}


class DisputeReviewForm(forms.ModelForm):
    decision = forms.ChoiceField(choices=DECISIONS, required=False)
    message = forms.CharField(
        required=False, widget=forms.Textarea(attrs={"rows": 3}),
        help_text="Shown to the buyer and the seller. For a decision, explain why.",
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
        "description", "desired_outcome", "deal_status_at_opening", "resolution_note", "resolved_by",
        "resolved_at", "created_at", "updated_at",
    ]
    fieldsets = [
        ("Dispute", {"fields": ["reference", "status", "deal_link", "deal_amount", "deal_status_at_opening"]}),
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

    def save_model(self, request, obj, form, change):
        obj.save(update_fields=["staff_note", "updated_at"])
        decision = form.cleaned_data.get("decision")
        text = form.cleaned_data.get("message", "")
        actions = {
            "reply": lambda: services.staff_message(obj, request.user, text),
            "start_review": lambda: services.start_review(obj, request.user),
            "refund": lambda: services.resolve(obj, request.user, refund=True, note=text),
            "release": lambda: services.resolve(obj, request.user, refund=False, note=text),
        }
        if not decision:
            return
        try:
            actions[decision]()
        except services.DisputeError as error:
            messages.error(request, f"Not applied: {error}")
        else:
            obj.refresh_from_db()
            messages.success(request, f"Done. Dispute status: {obj.get_status_display()}.")
