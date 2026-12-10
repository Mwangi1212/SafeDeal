"""Wallet API. Every figure comes from the ledger; the only thing a user can
ask for is a withdrawal of their own available balance, which the server
checks.

  GET  /api/wallet/            balances and totals
  GET  /api/wallet/history/    ledger journals touching my money, newest first
  POST /api/wallet/withdraw/   {amount}: send available money to my M-Pesa number
  POST /api/wallet/deposit/    {amount, phone_number}: M-Pesa prompt to add money
                               (then GET /api/payments/<id>/ until it finishes)
"""
from rest_framework import serializers, status
from rest_framework.generics import ListAPIView
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.payments import services as payments
from apps.payments.serializers import PaymentSerializer, PayoutSerializer

from . import services
from .serializers import HistorySerializer


def money(value):
    return f"{value:.2f}"


def summary_data(user):
    data = services.summary(user)
    return {key: money(value) if hasattr(value, "quantize") else value for key, value in data.items()}


class WalletView(APIView):
    def get(self, request):
        return Response(summary_data(request.user))


class HistoryView(ListAPIView):
    serializer_class = HistorySerializer

    def get_queryset(self):
        return services.history(self.request.user)


class WithdrawSerializer(serializers.Serializer):
    amount = serializers.DecimalField(max_digits=12, decimal_places=2, error_messages={
        "invalid": "Enter the amount as a number, for example 1500.", "required": "Enter an amount.",
    })


class WithdrawView(APIView):
    def post(self, request):
        data = WithdrawSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        try:
            payout = services.withdraw(request.user, data.validated_data["amount"])
        except services.WalletError as error:
            return Response({"detail": str(error)}, status=status.HTTP_400_BAD_REQUEST)
        return Response({"withdrawal": PayoutSerializer(payout).data, "wallet": summary_data(request.user)},
                        status=status.HTTP_201_CREATED)


class DepositSerializer(serializers.Serializer):
    amount = serializers.DecimalField(max_digits=12, decimal_places=2, error_messages={
        "invalid": "Enter the amount as a number, for example 1500.", "required": "Enter an amount.",
    })
    phone_number = serializers.CharField(max_length=20, error_messages={
        "blank": "Enter the M-Pesa number to pay from.", "required": "Enter the M-Pesa number to pay from.",
    })


class DepositView(APIView):
    def post(self, request):
        data = DepositSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        try:
            payment = payments.start_deposit(
                request.user, data.validated_data["phone_number"], data.validated_data["amount"],
            )
        except payments.PaymentError as error:
            return Response({"detail": str(error)}, status=status.HTTP_400_BAD_REQUEST)
        return Response(PaymentSerializer(payment).data, status=status.HTTP_201_CREATED)
