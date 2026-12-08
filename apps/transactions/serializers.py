from django.conf import settings
from rest_framework import serializers

from . import services
from .models import FeePayer, Transaction, TransactionEvent


def person(user):
    """What one party may see about the other: their name. Never email,
    phone or ID details."""
    if user is None:
        return None
    return {
        "name": user.get_full_name() or "SafeDeal user",
    }


def money(value):
    return f"{value:.2f}"


class CreateDealSerializer(serializers.Serializer):
    title = serializers.CharField(max_length=120, trim_whitespace=True, error_messages={
        "blank": "Say what is being sold.", "required": "Say what is being sold.",
    })
    description = serializers.CharField(max_length=2000, trim_whitespace=True, error_messages={
        "blank": "Describe the item: condition, model, anything agreed.",
        "required": "Describe the item: condition, model, anything agreed.",
    })
    amount = serializers.DecimalField(max_digits=12, decimal_places=2, error_messages={
        "invalid": "Enter the price as a number, for example 2500.",
        "required": "Enter the price.",
    })
    fee_payer = serializers.ChoiceField(choices=FeePayer.choices, error_messages={
        "invalid_choice": "Choose who pays the SafeDeal fee.", "required": "Choose who pays the SafeDeal fee.",
    })
    dispatch_days = serializers.IntegerField(
        min_value=settings.TRANSACTION_DISPATCH_DAYS_MIN, max_value=settings.TRANSACTION_DISPATCH_DAYS_MAX,
        error_messages={
            "min_value": f"Dispatch time must be at least {settings.TRANSACTION_DISPATCH_DAYS_MIN} day.",
            "max_value": f"Dispatch time can be at most {settings.TRANSACTION_DISPATCH_DAYS_MAX} days.",
            "required": "Choose how many days the seller has to dispatch.",
        },
    )
    delivery_notes = serializers.CharField(max_length=500, required=False, allow_blank=True, trim_whitespace=True)

    def validate_amount(self, value):
        low, high = settings.TRANSACTION_MIN_AMOUNT, settings.TRANSACTION_MAX_AMOUNT
        if not (low <= value <= high):
            raise serializers.ValidationError(f"The price must be between KES {low:,.0f} and KES {high:,.0f}.")
        return value


class ReasonSerializer(serializers.Serializer):
    reason = serializers.CharField(max_length=300, required=False, allow_blank=True, trim_whitespace=True)


class EventSerializer(serializers.ModelSerializer):
    label = serializers.CharField(source="get_action_display")
    by = serializers.SerializerMethodField()

    class Meta:
        model = TransactionEvent
        fields = ["action", "label", "from_status", "to_status", "note", "by", "created_at"]

    def get_by(self, event):
        if event.actor_id is None:
            return "SafeDeal"
        deal = event.transaction
        if event.actor_id == deal.buyer_id:
            return "Buyer"
        if event.actor_id == deal.seller_id:
            return "Seller"
        return "SafeDeal staff" if event.actor and event.actor.is_staff else "Participant"


class DealSerializer(serializers.ModelSerializer):
    """A deal as one of its parties sees it."""

    status_label = serializers.CharField(source="get_status_display")
    fee_payer_label = serializers.CharField(source="get_fee_payer_display")
    buyer = serializers.SerializerMethodField()
    seller = serializers.SerializerMethodField()
    my_side = serializers.SerializerMethodField()
    fees = serializers.SerializerMethodField()
    deadline = serializers.DateTimeField(read_only=True)
    invite_url = serializers.SerializerMethodField()
    can_cancel = serializers.SerializerMethodField()
    timeline = serializers.SerializerMethodField()

    class Meta:
        model = Transaction
        fields = [
            "reference", "title", "description", "amount", "currency", "fee_percent", "fee_payer",
            "fee_payer_label", "fees", "dispatch_days", "delivery_notes", "status", "status_label",
            "creator_side", "buyer", "seller", "my_side", "accept_by", "accepted_at", "pay_by",
            "deadline", "closed_at", "close_reason", "created_at", "invite_url", "can_cancel", "timeline",
        ]

    def _user(self):
        return self.context["request"].user

    def get_buyer(self, deal):
        return person(deal.buyer)

    def get_seller(self, deal):
        return person(deal.seller)

    def get_my_side(self, deal):
        side = deal.side_of(self._user())
        return side.value if side else None

    def get_fees(self, deal):
        return {key: money(value) for key, value in deal.fees().items()}

    def get_invite_url(self, deal):
        # Only the creator needs the link, and only while it can be used.
        if self._user().pk != deal.created_by_id or deal.status != "pending_acceptance":
            return None
        return f"{settings.SITE_URL}/deal/{deal.invite_token}"

    def get_can_cancel(self, deal):
        return services.check_can_cancel(self._user(), deal) is None

    def get_timeline(self, deal):
        if not self.context.get("with_timeline"):
            return None
        return EventSerializer(deal.events.select_related("actor", "transaction"), many=True).data


class InvitationSerializer(serializers.ModelSerializer):
    """What the person opening an invitation link sees before accepting."""

    fees = serializers.SerializerMethodField()
    fee_payer_label = serializers.CharField(source="get_fee_payer_display")
    invited_side = serializers.SerializerMethodField()
    created_by = serializers.SerializerMethodField()
    can_respond = serializers.SerializerMethodField()
    blocked_reason = serializers.SerializerMethodField()
    status_label = serializers.CharField(source="get_status_display")

    class Meta:
        model = Transaction
        fields = [
            "reference", "title", "description", "amount", "currency", "fee_percent", "fee_payer",
            "fee_payer_label", "fees", "dispatch_days", "delivery_notes", "status", "status_label",
            "creator_side", "invited_side", "created_by", "accept_by", "can_respond", "blocked_reason",
        ]

    def _user(self):
        return self.context["request"].user

    def get_fees(self, deal):
        return {key: money(value) for key, value in deal.fees().items()}

    def get_invited_side(self, deal):
        return deal.invited_side.value

    def get_created_by(self, deal):
        return person(deal.created_by)

    def get_blocked_reason(self, deal):
        return services.check_can_respond(self._user(), deal)

    def get_can_respond(self, deal):
        return self.get_blocked_reason(deal) is None
