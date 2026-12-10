from django.conf import settings
from rest_framework import serializers

from apps.payments import services as payments
from apps.payments.serializers import PaymentSerializer, PayoutSerializer

from . import services, sharing
from .models import Side, Transaction, TransactionEvent



def wallet_balance(user):
    from apps.wallet.models import Account
    from apps.wallet.services import balance

    return balance(user, Account.AVAILABLE)


def person(user):
    """What one party may see about another: their name only. Never their
    email or phone number."""
    if user is None:
        return None
    return {"name": user.get_full_name() or "SafeDeal user"}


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
    dispatch_days = serializers.IntegerField(
        min_value=settings.TRANSACTION_DISPATCH_DAYS_MIN, max_value=settings.TRANSACTION_DISPATCH_DAYS_MAX,
        error_messages={
            "min_value": f"Dispatch time must be at least {settings.TRANSACTION_DISPATCH_DAYS_MIN} day.",
            "max_value": f"Dispatch time can be at most {settings.TRANSACTION_DISPATCH_DAYS_MAX} days.",
            "required": "Choose how many days the seller has to dispatch.",
        },
    )
    delivery_notes = serializers.CharField(max_length=500, required=False, allow_blank=True, trim_whitespace=True)
    # Seller Details (buyers): who to invite. Checked in services.clean_seller_details.
    seller_name = serializers.CharField(max_length=150, required=False, allow_blank=True, trim_whitespace=True)
    seller_email = serializers.CharField(max_length=254, required=False, allow_blank=True, trim_whitespace=True)
    seller_phone = serializers.CharField(max_length=30, required=False, allow_blank=True, trim_whitespace=True)

    def validate_amount(self, value):
        if value != value.to_integral_value():
            raise serializers.ValidationError("Enter the price in whole shillings: M-Pesa does not handle cents.")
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
        if event.actor_id == deal.agent_id:
            return "Agent"
        return "SafeDeal staff" if event.actor and event.actor.is_staff else "Participant"


class ActivitySerializer(EventSerializer):
    """A timeline event shown in the History page, with the deal it belongs to."""

    deal = serializers.SerializerMethodField()

    class Meta(EventSerializer.Meta):
        fields = EventSerializer.Meta.fields + ["id", "deal"]

    def get_deal(self, event):
        deal = event.transaction
        user = self.context["request"].user
        side = deal.side_of(user)
        mine = side.value if side else ("seller" if sharing.is_invited_seller(user, deal) else "agent")
        return {"reference": deal.reference, "title": deal.title, "amount": money(deal.amount),
                "status": deal.status, "my_side": mine}


class DealSerializer(serializers.ModelSerializer):
    """A deal as one of its people (buyer, seller or agent) sees it. The
    can_* flags come from the same rule functions that enforce the actions,
    so the page never offers a button the server would refuse."""

    status_label = serializers.CharField(source="get_status_display")
    fee_payer_label = serializers.CharField(source="get_fee_payer_display")
    buyer = serializers.SerializerMethodField()
    seller = serializers.SerializerMethodField()
    agent = serializers.SerializerMethodField()
    my_side = serializers.SerializerMethodField()
    my_role = serializers.SerializerMethodField()
    fees = serializers.SerializerMethodField()
    deadline = serializers.DateTimeField(read_only=True)
    invite_links = serializers.SerializerMethodField()
    seller_invitation = serializers.SerializerMethodField()
    respond_token = serializers.SerializerMethodField()
    shipment = serializers.SerializerMethodField()
    payment = serializers.SerializerMethodField()
    can_cancel = serializers.SerializerMethodField()
    can_dispatch = serializers.SerializerMethodField()
    can_mark_delivered = serializers.SerializerMethodField()
    can_confirm = serializers.SerializerMethodField()
    can_refund = serializers.SerializerMethodField()
    dispute = serializers.SerializerMethodField()
    can_dispute = serializers.SerializerMethodField()
    timeline = serializers.SerializerMethodField()

    class Meta:
        model = Transaction
        fields = [
            "reference", "title", "description", "amount", "currency", "fee_percent", "fee_payer",
            "fee_payer_label", "fees", "dispatch_days", "delivery_notes", "status", "status_label",
            "creator_side", "buyer", "seller", "agent", "my_side", "my_role", "accept_by", "accepted_at", "pay_by",
            "paid_at", "dispatch_by", "confirm_by", "deadline", "closed_at", "close_reason", "created_at",
            "invite_links", "seller_invitation", "respond_token", "shipment", "payment", "can_cancel", "can_dispatch", "can_mark_delivered",
            "can_confirm", "can_refund", "dispute", "can_dispute", "timeline",
        ]

    def _user(self):
        return self.context["request"].user

    def _detail(self):
        return bool(self.context.get("with_timeline"))

    def get_buyer(self, deal):
        return person(deal.buyer)

    def get_seller(self, deal):
        return person(deal.seller)

    def get_agent(self, deal):
        return person(deal.created_by) if deal.is_agent_deal else None

    def get_my_side(self, deal):
        side = deal.side_of(self._user())
        return side.value if side else None

    def get_my_role(self, deal):
        side = deal.side_of(self._user())
        if side:
            return side.value
        if sharing.is_invited_seller(self._user(), deal):
            return "seller"  # sent to them from their link; not accepted yet
        return "agent"

    def get_fees(self, deal):
        return {key: money(value) for key, value in deal.fees().items()}

    def get_invite_links(self, deal):
        """The links still waiting to be used, for the deal's creator only."""
        if self._user().pk != deal.created_by_id or deal.status != "pending_acceptance":
            return []
        links = []
        if not deal.buyer_id:
            links.append({"side": "buyer", "url": f"{settings.SITE_URL}/deal/{deal.invite_token}"})
        if not deal.seller_id and not deal.invited_user_id:  # a link-started deal goes to its seller directly
            token = deal.seller_invite_token if deal.is_agent_deal else deal.invite_token
            links.append({"side": "seller", "url": f"{settings.SITE_URL}/deal/{token}"})
        return links

    def get_seller_invitation(self, deal):
        """The seller the buyer invited, and how the invitation stands. Only
        for the person who created the deal."""
        invitation = getattr(deal, "seller_invitation", None)  # reverse one-to-one: missing = None
        if invitation is None or self._user().pk != deal.created_by_id:
            return None
        return {
            "name": invitation.name, "email": invitation.email, "phone": invitation.phone_number,
            "status": invitation.status, "emailed_at": invitation.emailed_at,
        }

    def get_respond_token(self, deal):
        """For the seller a link-started deal was sent to: the token that
        lets them accept or decline it from the deal page."""
        user = self._user()
        if deal.status == "pending_acceptance" and sharing.is_invited_seller(user, deal):
            return deal.invite_token
        return None

    def get_shipment(self, deal):
        shipment = getattr(deal, "shipment", None)  # reverse one-to-one: missing = not dispatched
        if shipment is None:
            return None
        return {
            "method": shipment.method, "method_label": shipment.get_method_display(),
            "courier": shipment.courier, "tracking_number": shipment.tracking_number, "note": shipment.note,
            "dispatched_at": shipment.dispatched_at, "delivered_at": shipment.delivered_at,
        }

    def get_payment(self, deal):
        """Money in and out of escrow for this deal. The buyer sees their
        payment attempts; everyone sees what was secured and paid out."""
        if not self._detail():
            return None
        user = self._user()
        is_buyer = deal.side_of(user) == Side.BUYER
        attempts = deal.payments.all() if is_buyer else deal.payments.filter(status="success")
        pending = payments.pending_payment(deal) if is_buyer else None
        can_pay = payments.check_can_pay(user, deal) is None
        return {
            "mode": payments.payment_mode(),
            "can_pay": can_pay,
            "wallet_available": money(wallet_balance(user)) if can_pay else None,
            "pending": PaymentSerializer(pending).data if pending else None,
            "attempts": PaymentSerializer(attempts, many=True).data,
            # Each person sees the money paid out to them.
            "payouts": PayoutSerializer(deal.payouts.filter(recipient=user), many=True).data,
        }

    def get_can_cancel(self, deal):
        return services.check_can_cancel(self._user(), deal) is None

    def get_can_dispatch(self, deal):
        return deal.status == "awaiting_dispatch" and deal.side_of(self._user()) == Side.SELLER

    def get_can_mark_delivered(self, deal):
        return deal.status == "shipped" and deal.side_of(self._user()) is not None

    def get_can_confirm(self, deal):
        return deal.status in ("shipped", "awaiting_confirmation") and deal.side_of(self._user()) == Side.BUYER

    def get_can_refund(self, deal):
        return deal.status == "awaiting_dispatch" and deal.side_of(self._user()) == Side.SELLER

    def get_dispute(self, deal):
        dispute = getattr(deal, "dispute", None)  # reverse one-to-one: missing = no dispute
        return {"reference": dispute.reference, "status": dispute.status} if dispute else None

    def get_can_dispute(self, deal):
        from apps.disputes.services import check_can_open  # disputes imports this app

        return check_can_open(self._user(), deal) is None

    def get_timeline(self, deal):
        if not self._detail():
            return None
        return EventSerializer(deal.events.select_related("actor", "transaction"), many=True).data


class InvitationSerializer(serializers.ModelSerializer):
    """What the person opening an invitation link sees before accepting."""

    fees = serializers.SerializerMethodField()
    fee_payer_label = serializers.CharField(source="get_fee_payer_display")
    invited_side = serializers.SerializerMethodField()
    created_by = serializers.SerializerMethodField()
    other_party = serializers.SerializerMethodField()
    invitee = serializers.SerializerMethodField()
    can_respond = serializers.SerializerMethodField()
    blocked_reason = serializers.SerializerMethodField()
    status_label = serializers.CharField(source="get_status_display")

    class Meta:
        model = Transaction
        fields = [
            "reference", "title", "description", "amount", "currency", "fee_percent", "fee_payer",
            "fee_payer_label", "fees", "dispatch_days", "delivery_notes", "status", "status_label",
            "creator_side", "invited_side", "created_by", "other_party", "invitee", "accept_by", "can_respond",
            "blocked_reason",
        ]

    def _user(self):
        return self.context["request"].user

    def _side(self, deal):
        return deal.side_for_token(self.context["token"])

    def get_fees(self, deal):
        return {key: money(value) for key, value in deal.fees().items()}

    def get_invited_side(self, deal):
        return self._side(deal).value

    def get_created_by(self, deal):
        return person(deal.created_by)

    def get_other_party(self, deal):
        """For an agent's deal: the other person, if they already accepted."""
        if not deal.is_agent_deal:
            return None
        other = deal.seller if self._side(deal) == Side.BUYER else deal.buyer
        return person(other)

    def get_invitee(self, deal):
        """Who a buyer invited by name (first name only here)."""
        invitation = getattr(deal, "seller_invitation", None)
        return {"first_name": invitation.name.split(" ")[0]} if invitation else None

    def get_blocked_reason(self, deal):
        return services.check_can_respond(self._user(), deal, self._side(deal))

    def get_can_respond(self, deal):
        return self.get_blocked_reason(deal) is None
