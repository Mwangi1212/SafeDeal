"""Payments API.

For signed-in buyers:
  POST /api/transactions/<reference>/pay/       send the M-Pesa prompt {phone_number}
  POST /api/transactions/<reference>/pay-from-wallet/   pay from my available wallet balance
  GET  /api/payments/<id>/                      a payment's status (asks M-Pesa when needed)
  POST /api/payments/<id>/simulate/             test mode only: {approve: true|false}

For staff only:
  POST /api/payments/<id>/reverse/              send an M-Pesa payment back {reason}

For Safaricom (no sign-in; the secret in the path is the check):
  POST /api/payments/callbacks/<secret>/stk/          STK Push result
  POST /api/payments/callbacks/<secret>/b2c/result/   payout result
  POST /api/payments/callbacks/<secret>/b2c/timeout/  payout timed out in Safaricom's queue
  POST /api/payments/callbacks/<secret>/reversal/result/   reversal result
  POST /api/payments/callbacks/<secret>/reversal/timeout/  reversal timed out in Safaricom's queue

Callbacks always answer "accepted" once the secret matches: Safaricom
retries otherwise, and a payment we don't recognise is logged, not an error
to send back.
"""
import json
import logging

from django.conf import settings
from django.http import Http404
from django.shortcuts import get_object_or_404
from django.utils.crypto import constant_time_compare
from django.utils.decorators import method_decorator
from django.views.decorators.csrf import csrf_exempt
from rest_framework import serializers, status
from rest_framework.permissions import AllowAny, BasePermission
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.transactions.views import deal_response, my_deals

from . import mpesa, services
from .models import Payment, Payout
from .serializers import PaymentSerializer, PayoutSerializer

logger = logging.getLogger(__name__)


class StartPaymentSerializer(serializers.Serializer):
    phone_number = serializers.CharField(max_length=20, error_messages={
        "blank": "Enter the M-Pesa number to pay from.", "required": "Enter the M-Pesa number to pay from.",
    })


class StartPaymentView(APIView):
    def post(self, request, reference):
        deal = get_object_or_404(my_deals(request.user), reference=reference)
        data = StartPaymentSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        try:
            payment = services.start_payment(request.user, deal, data.validated_data["phone_number"])
        except services.PaymentError as error:
            return Response({"detail": str(error)}, status=status.HTTP_400_BAD_REQUEST)
        return Response(PaymentSerializer(payment).data, status=status.HTTP_201_CREATED)


class PayFromWalletView(APIView):
    def post(self, request, reference):
        deal = get_object_or_404(my_deals(request.user), reference=reference)
        try:
            deal = services.pay_from_wallet(request.user, deal)
        except services.PaymentError as error:
            return Response({"detail": str(error)}, status=status.HTTP_400_BAD_REQUEST)
        return deal_response(request, deal)


def my_payment(request, pk):
    return get_object_or_404(Payment.objects.select_related("transaction"), reference=pk, payer=request.user)


class PaymentStatusView(APIView):
    def get(self, request, pk):
        payment = services.refresh_payment(my_payment(request, pk))
        return Response(PaymentSerializer(payment).data)


class SimulatePaymentView(APIView):
    def post(self, request, pk):
        payment = my_payment(request, pk)
        try:
            payment = services.simulate_result(request.user, payment, bool(request.data.get("approve")))
        except services.PaymentError as error:
            return Response({"detail": str(error)}, status=status.HTTP_400_BAD_REQUEST)
        if payment.transaction_id is None:  # a deposit: answer with the payment and the new balances
            from apps.wallet.views import summary_data

            return Response({"payment": PaymentSerializer(payment).data, "wallet": summary_data(request.user)})
        return deal_response(request, payment.transaction)


class IsSuperuser(BasePermission):
    """Reversals move real money: superusers only, like the admin."""

    def has_permission(self, request, view):
        return bool(request.user and request.user.is_active and request.user.is_superuser)


class ReversePaymentView(APIView):
    permission_classes = [IsSuperuser]

    def post(self, request, pk):
        payment = get_object_or_404(Payment, reference=pk)
        try:
            payout = services.reverse_payment(payment, staff_user=request.user,
                                              reason=str(request.data.get("reason", "")))
        except services.PaymentError as error:
            return Response({"detail": str(error)}, status=status.HTTP_400_BAD_REQUEST)
        return Response(PayoutSerializer(payout).data, status=status.HTTP_201_CREATED)


# --- Safaricom callbacks ----------------------------------------------------------

@method_decorator(csrf_exempt, name="dispatch")
class MpesaCallbackView(APIView):
    authentication_classes = []
    permission_classes = [AllowAny]

    def post(self, request, secret):
        if not constant_time_compare(secret, settings.MPESA_CALLBACK_SECRET):
            raise Http404
        try:
            body = json.loads(request.body)
            self.handle(body)
        except (ValueError, KeyError, TypeError):
            logger.exception("M-Pesa sent a callback we could not read.")
        return Response({"ResultCode": 0, "ResultDesc": "Accepted"})


class StkCallbackView(MpesaCallbackView):
    def handle(self, body):
        result = mpesa.parse_stk_callback(body)
        payment = Payment.objects.filter(checkout_request_id=result["checkout_request_id"]).first()
        if payment is None:
            logger.warning("STK callback for an unknown CheckoutRequestID %s.", result["checkout_request_id"])
            return
        services.finish_payment(
            payment, result_code=result["result_code"], result_desc=result["result_desc"],
            receipt=result["receipt"], amount=result["amount"],
        )


class B2cResultView(MpesaCallbackView):
    def handle(self, body):
        result = mpesa.parse_b2c_result(body)
        payout = Payout.objects.filter(reference=result["originator_conversation_id"]).first() \
            if _is_uuid(result["originator_conversation_id"]) else None
        if payout is None:
            payout = Payout.objects.filter(conversation_id=result["conversation_id"]).exclude(conversation_id="").first()
        if payout is None:
            logger.warning("B2C result for an unknown payout %s.", result["originator_conversation_id"])
            return
        services.finish_payout(
            payout, success=result["result_code"] == 0, receipt=result["receipt"],
            result_code=result["result_code"], result_desc=result["result_desc"],
        )


class B2cTimeoutView(MpesaCallbackView):
    def handle(self, body):
        result = body.get("Result") or {}
        originator = result.get("OriginatorConversationID", "")
        payout = Payout.objects.filter(reference=originator).first() if _is_uuid(originator) else None
        if payout:
            services.finish_payout(payout, success=False, result_desc="M-Pesa timed out before sending.")


def _is_uuid(value):
    import uuid

    try:
        uuid.UUID(str(value))
        return True
    except ValueError:
        return False


def _reversal_for(result):
    """Safaricom identifies a reversal by the ConversationID it gave us."""
    ids = [i for i in (result.get("ConversationID"), result.get("OriginatorConversationID")) if i]
    return Payout.objects.filter(kind=Payout.Kind.REVERSAL, conversation_id__in=ids).first() if ids else None


class ReversalResultView(MpesaCallbackView):
    def handle(self, body):
        parsed = mpesa.parse_b2c_result(body)  # same shape as a B2C result
        payout = _reversal_for(body["Result"])
        if payout is None:
            logger.warning("Reversal result for an unknown conversation %s.", parsed["conversation_id"])
            return
        services.finish_payout(
            payout, success=parsed["result_code"] == 0, receipt=parsed["receipt"],
            result_code=parsed["result_code"], result_desc=parsed["result_desc"],
        )


class ReversalTimeoutView(MpesaCallbackView):
    def handle(self, body):
        payout = _reversal_for(body.get("Result") or {})
        if payout:
            services.finish_payout(payout, success=False, result_desc="M-Pesa timed out before reversing.")
