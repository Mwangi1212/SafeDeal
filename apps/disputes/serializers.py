from rest_framework import serializers

from .models import DesiredOutcome, Dispute, DisputeMessage, DisputeReason


class OpenDisputeSerializer(serializers.Serializer):
    reference = serializers.CharField(max_length=11, error_messages={"required": "Choose the transaction."})
    reason = serializers.ChoiceField(choices=DisputeReason.choices, error_messages={
        "invalid_choice": "Choose what went wrong.", "required": "Choose what went wrong.",
    })
    description = serializers.CharField(max_length=3000, trim_whitespace=True, error_messages={
        "blank": "Describe what happened.", "required": "Describe what happened.",
    })
    desired_outcome = serializers.ChoiceField(choices=DesiredOutcome.choices, error_messages={
        "invalid_choice": "Choose the outcome you are asking for.",
        "required": "Choose the outcome you are asking for.",
    })

    def validate_description(self, value):
        if len(value) < 20:
            raise serializers.ValidationError("Describe what happened in a few sentences (at least 20 characters).")
        return value


class MessageInputSerializer(serializers.Serializer):
    body = serializers.CharField(max_length=2000, trim_whitespace=True, error_messages={
        "blank": "Write a message first.", "required": "Write a message first.",
    })


class MessageSerializer(serializers.ModelSerializer):
    author_label = serializers.SerializerMethodField()
    is_me = serializers.SerializerMethodField()

    class Meta:
        model = DisputeMessage
        fields = ["id", "author_role", "author_label", "is_me", "body", "created_at"]

    def get_is_me(self, message):
        return message.author_id is not None and message.author_id == self.context["request"].user.pk

    def get_author_label(self, message):
        if message.author_role in {"buyer", "seller"}:
            return "You" if self.get_is_me(message) else message.get_author_role_display()
        return "SafeDeal"


class DisputeSerializer(serializers.ModelSerializer):
    """A dispute as one of the deal's parties sees it (never the staff note)."""

    status_label = serializers.CharField(source="get_status_display")
    reason_label = serializers.CharField(source="get_reason_display")
    desired_outcome_label = serializers.CharField(source="get_desired_outcome_display")
    deal = serializers.SerializerMethodField()
    my_side = serializers.SerializerMethodField()
    opened_by_me = serializers.SerializerMethodField()
    is_active = serializers.BooleanField(read_only=True)
    messages = serializers.SerializerMethodField()

    class Meta:
        model = Dispute
        fields = [
            "reference", "status", "status_label", "is_active", "reason", "reason_label", "description",
            "desired_outcome", "desired_outcome_label", "opened_by_side", "opened_by_me", "my_side",
            "resolution_note", "resolved_at", "created_at", "updated_at", "deal", "messages",
        ]

    def _user(self):
        return self.context["request"].user

    def get_deal(self, dispute):
        deal = dispute.transaction
        return {
            "reference": deal.reference, "title": deal.title, "amount": f"{deal.amount:.2f}",
            "status": deal.status,
        }

    def get_my_side(self, dispute):
        side = dispute.transaction.side_of(self._user())
        return side.value if side else None

    def get_opened_by_me(self, dispute):
        return dispute.opened_by_id == self._user().pk

    def get_messages(self, dispute):
        if not self.context.get("with_messages"):
            return None
        return MessageSerializer(dispute.messages.all(), many=True, context=self.context).data
