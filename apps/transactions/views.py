"""API for deals.

  GET  /api/transactions/                       my deals (?status=open|closed)
  POST /api/transactions/                       create a deal (buyer or seller)
  GET  /api/transactions/rules/                 fee, limits and deadlines for the form
  GET  /api/transactions/summary/               counts for the dashboard
  GET  /api/transactions/<reference>/           one of my deals, with its timeline
  POST /api/transactions/<reference>/cancel/    cancel (rules in services.check_can_cancel)
  GET  /api/transactions/invite/<token>/        preview an invitation (signed in)
  POST /api/transactions/invite/<token>/accept/
  POST /api/transactions/invite/<token>/decline/

People only reach deals they are part of: anything else is a 404, so a
guessed reference reveals nothing. Invitations are reached by their secret
token only.
"""
from django.db.models import Q
from django.shortcuts import get_object_or_404
from rest_framework import status
from rest_framework.generics import ListAPIView
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from . import services
from .models import OPEN_STATUSES, Transaction
from .serializers import CreateDealSerializer, DealSerializer, InvitationSerializer, ReasonSerializer


def my_deals(user):
    return Transaction.objects.filter(
        Q(created_by=user) | Q(buyer=user) | Q(seller=user)
    ).select_related("buyer", "seller", "created_by")


def deal_response(request, deal, http_status=status.HTTP_200_OK):
    data = DealSerializer(deal, context={"request": request, "with_timeline": True}).data
    return Response(data, status=http_status)


def rule_error(error):
    return Response({"detail": str(error)}, status=status.HTTP_400_BAD_REQUEST)


class RulesView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        return Response(services.rules())


class SummaryView(APIView):
    """Counts for the dashboard tiles."""

    permission_classes = [IsAuthenticated]

    def get(self, request):
        user = request.user
        deals = my_deals(user)
        for deal in deals.filter(status__in=["pending_acceptance", "awaiting_payment"]):
            services.expire_if_overdue(deal)
        return Response({
            "active": deals.filter(status__in=OPEN_STATUSES).count(),
            # Phase 2: the only step waiting on a user is the buyer's payment.
            "awaiting_you": deals.filter(status="awaiting_payment", buyer=user).count(),
            "completed": deals.filter(status="completed").count(),
            "disputed": deals.filter(status="disputed").count(),
        })


class DealListCreateView(ListAPIView):
    serializer_class = DealSerializer

    def get_permissions(self):
        if self.request.method == "POST":
            return [IsAuthenticated()]
        return [IsAuthenticated()]

    def get_queryset(self):
        deals = my_deals(self.request.user)
        wanted = self.request.query_params.get("status")
        if wanted == "open":
            deals = deals.filter(status__in=OPEN_STATUSES)
        elif wanted == "closed":
            deals = deals.exclude(status__in=OPEN_STATUSES)
        return deals

    def list(self, request, *args, **kwargs):
        # Close anything past its deadline before showing it.
        for deal in self.get_queryset().filter(status__in=["pending_acceptance", "awaiting_payment"]):
            services.expire_if_overdue(deal)
        return super().list(request, *args, **kwargs)

    def post(self, request):
        data = CreateDealSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        try:
            deal = services.create_deal(request.user, **data.validated_data)
        except services.DealError as error:
            return rule_error(error)
        return deal_response(request, deal, status.HTTP_201_CREATED)


class DealDetailView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, reference):
        deal = get_object_or_404(my_deals(request.user), reference=reference)
        return deal_response(request, services.expire_if_overdue(deal))


class DealCancelView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, reference):
        deal = get_object_or_404(my_deals(request.user), reference=reference)
        data = ReasonSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        try:
            deal = services.cancel_deal(request.user, deal, data.validated_data.get("reason", ""))
        except services.DealError as error:
            return rule_error(error)
        return deal_response(request, deal)


def invitation(token):
    return get_object_or_404(Transaction.objects.select_related("created_by"), invite_token=token)


class InvitationView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, token):
        deal = services.expire_if_overdue(invitation(token))
        # The other party of an accepted deal is sent to the deal itself.
        if deal.is_party(request.user) and deal.created_by_id != request.user.pk:
            return Response({"reference": deal.reference, "already_joined": True})
        return Response(InvitationSerializer(deal, context={"request": request}).data)


class InvitationAcceptView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, token):
        try:
            deal = services.accept_invitation(request.user, invitation(token))
        except services.DealError as error:
            return rule_error(error)
        return deal_response(request, deal)


class InvitationDeclineView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, token):
        data = ReasonSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        try:
            services.decline_invitation(request.user, invitation(token), data.validated_data.get("reason", ""))
        except services.DealError as error:
            return rule_error(error)
        return Response({"detail": "You declined this deal. The other person can see that it was declined."})
