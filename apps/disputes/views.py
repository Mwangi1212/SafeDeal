"""Disputes API. People only reach disputes on deals they are part of:
anything else is a 404.

  GET  /api/disputes/                         my disputes (?status=active|resolved)
  POST /api/disputes/                         open one on a deal (by reference)
  GET  /api/disputes/options/                 reasons and outcomes for the form
  GET  /api/disputes/<reference>/             one dispute with its message thread
  POST /api/disputes/<reference>/messages/    add a message
"""
from django.db.models import Q
from django.shortcuts import get_object_or_404
from rest_framework import status
from rest_framework.generics import ListAPIView
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.transactions.views import my_deals

from . import services
from .models import ACTIVE_DISPUTE_STATUSES, DesiredOutcome, Dispute, DisputeReason
from .serializers import DisputeSerializer, MessageInputSerializer, OpenDisputeSerializer


def my_disputes(user):
    return Dispute.objects.filter(
        # The agent who arranged a deal can follow its dispute (read-only).
        Q(transaction__buyer=user) | Q(transaction__seller=user) | Q(transaction__created_by=user)
    ).select_related("transaction")


def detail_response(request, dispute, http_status=status.HTTP_200_OK):
    data = DisputeSerializer(dispute, context={"request": request, "with_messages": True}).data
    return Response(data, status=http_status)


def rule_error(error):
    return Response({"detail": str(error)}, status=status.HTTP_400_BAD_REQUEST)


class OptionsView(APIView):
    def get(self, request):
        return Response({
            "reasons": [{"value": v, "label": label} for v, label in DisputeReason.choices],
            "outcomes": [{"value": v, "label": label} for v, label in DesiredOutcome.choices],
        })


class DisputeListCreateView(ListAPIView):
    serializer_class = DisputeSerializer

    def get_queryset(self):
        disputes = my_disputes(self.request.user)
        wanted = self.request.query_params.get("status")
        if wanted == "active":
            disputes = disputes.filter(status__in=ACTIVE_DISPUTE_STATUSES)
        elif wanted == "resolved":
            disputes = disputes.exclude(status__in=ACTIVE_DISPUTE_STATUSES)
        return disputes

    def post(self, request):
        data = OpenDisputeSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        values = dict(data.validated_data)
        deal = get_object_or_404(my_deals(request.user), reference=values.pop("reference"))
        try:
            dispute = services.open_dispute(request.user, deal, **values)
        except services.DisputeError as error:
            return rule_error(error)
        return detail_response(request, dispute, status.HTTP_201_CREATED)


class DisputeDetailView(APIView):
    def get(self, request, reference):
        return detail_response(request, get_object_or_404(my_disputes(request.user), reference=reference))


class DisputeMessageView(APIView):
    def post(self, request, reference):
        dispute = get_object_or_404(my_disputes(request.user), reference=reference)
        data = MessageInputSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        try:
            services.add_message(request.user, dispute, data.validated_data["body"])
        except services.DisputeError as error:
            return rule_error(error)
        return detail_response(request, dispute, status.HTTP_201_CREATED)
