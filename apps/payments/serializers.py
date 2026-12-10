from rest_framework import serializers

from .models import Payment, Payout


def masked_phone(number):
    """+254712345678 -> 0712 *** 678: enough to recognise, not to copy."""
    if not number:
        return ""
    if number.startswith("+254") and len(number) == 13:
        local = "0" + number[4:]
        return f"{local[:4]} *** {local[-3:]}"
    return number[:4] + " *** " + number[-3:]


class PaymentSerializer(serializers.ModelSerializer):
    id = serializers.UUIDField(source="reference")
    status_label = serializers.CharField(source="get_status_display")
    phone = serializers.SerializerMethodField()
    deal = serializers.SerializerMethodField()
    message = serializers.CharField(source="result_desc")

    class Meta:
        model = Payment
        fields = ["id", "purpose", "deal", "amount", "status", "status_label", "provider", "phone", "mpesa_receipt",
                  "message", "created_at", "completed_at"]

    def get_phone(self, payment):
        return masked_phone(payment.phone_number)

    def get_deal(self, payment):
        return payment.transaction.reference if payment.transaction_id else None


class PayoutSerializer(serializers.ModelSerializer):
    kind_label = serializers.CharField(source="get_kind_display")
    status_label = serializers.CharField(source="get_status_display")
    phone = serializers.SerializerMethodField()

    class Meta:
        model = Payout
        fields = ["kind", "kind_label", "amount", "status", "status_label", "provider", "phone", "mpesa_receipt",
                  "created_at", "completed_at"]

    def get_phone(self, payout):
        return masked_phone(payout.phone_number)
