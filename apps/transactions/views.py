"""API for deals.

  GET  /api/transactions/                       my deals (?status=open|closed)
  POST /api/transactions/                       create a deal (buyer, seller or agent)
  GET  /api/transactions/rules/                 fee, limits and deadlines for the form
  GET  /api/transactions/summary/               counts for the dashboard
  GET  /api/transactions/activity/              history: events on all my deals, newest first
  GET  /api/transactions/<reference>/           one of my deals, with its timeline
  POST /api/transactions/<reference>/cancel/    cancel before payment
  POST /api/transactions/<reference>/dispatch/  seller: item sent {method, courier, tracking_number, note}
  POST /api/transactions/<reference>/delivered/ buyer or seller: item arrived
  POST /api/transactions/<reference>/confirm/   buyer: all good, release the payment
  POST /api/transactions/<reference>/refund/    seller: can't deliver, refund the buyer
  GET  /api/transactions/invite/<token>/        preview an invitation (signed in)
  GET  /api/transactions/invite/<token>/preview/  public: who invited you, to what (no sign-in)
  POST /api/transactions/invite/<token>/accept/
  POST /api/transactions/invite/<token>/decline/
  GET  /api/share/me/                           my personal link (sellers and agents)
  GET  /api/share/<code>/                       public: whose link this is (no sign-in)
  POST /api/share/<code>/deals/                 a buyer starts a deal from the link

Paying is in apps/payments (POST /api/transactions/<reference>/pay/).

People only reach deals they are part of: anything else is a 404, so a
guessed reference reveals nothing. Invitations are reached by their secret
token only.
"""
from django.db.models import Q
from django.shortcuts import get_object_or_404
from rest_framework import serializers, status
from rest_framework.generics import ListAPIView
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from . import services, sharing
from .models import OPEN_STATUSES, Side, Transaction, TransactionEvent, TransactionStatus
from .serializers import (
    ActivitySerializer,
    money,
    CreateDealSerializer,
    DealSerializer,
    InvitationSerializer,
    ReasonSerializer,
)

S = TransactionStatus
CHECK_DEADLINES = [S.PENDING_ACCEPTANCE, S.AWAITING_PAYMENT, S.AWAITING_DISPATCH, S.AWAITING_CONFIRMATION]


def my_deals(user):
    return Transaction.objects.filter(
        Q(created_by=user) | Q(buyer=user) | Q(seller=user) | Q(invited_user=user)
    ).select_related("buyer", "seller", "created_by", "dispute", "shipment")


def apply_deadlines(deals):
    for deal in deals.filter(status__in=CHECK_DEADLINES):
        services.process_if_overdue(deal)


def deal_response(request, deal, http_status=status.HTTP_200_OK):
    deal = my_deals(request.user).get(pk=deal.pk)  # fresh copy, with everything it links to
    data = DealSerializer(deal, context={"request": request, "with_timeline": True}).data
    return Response(data, status=http_status)


def rule_error(error):
    return Response({"detail": str(error)}, status=status.HTTP_400_BAD_REQUEST)


class RulesView(APIView):
    def get(self, request):
        return Response(services.rules())


def waiting_on(user, deal):
    """True when the deal's next step is this user's to take."""
    side = deal.side_of(user)
    if deal.status == S.PENDING_ACCEPTANCE:
        return sharing.is_invited_seller(user, deal)  # a buyer's deal from my link
    if deal.status == S.AWAITING_PAYMENT:
        return side == "buyer"
    if deal.status == S.AWAITING_DISPATCH:
        return side == "seller"
    if deal.status in (S.SHIPPED, S.AWAITING_CONFIRMATION):
        return side == "buyer"
    return False


class SummaryView(APIView):
    """Counts for the dashboard tiles."""

    def get(self, request):
        deals = my_deals(request.user)
        apply_deadlines(deals)
        open_deals = deals.filter(status__in=OPEN_STATUSES)
        return Response({
            "active": open_deals.count(),
            "awaiting_you": sum(1 for deal in open_deals if waiting_on(request.user, deal)),
            "completed": deals.filter(status=S.COMPLETED).count(),
            "disputed": deals.filter(status=S.DISPUTED).count(),
        })


class ActivityView(ListAPIView):
    """History: every timeline event on every deal I am part of, newest first."""

    serializer_class = ActivitySerializer

    def get_queryset(self):
        return (
            TransactionEvent.objects
            .filter(transaction__in=my_deals(self.request.user).values("pk"))
            .select_related("transaction", "actor")
            .order_by("-created_at", "-pk")
        )


class DealListCreateView(ListAPIView):
    serializer_class = DealSerializer

    def get_queryset(self):
        deals = my_deals(self.request.user)
        wanted = self.request.query_params.get("status")
        if wanted == "open":
            deals = deals.filter(status__in=OPEN_STATUSES)
        elif wanted == "closed":
            deals = deals.exclude(status__in=OPEN_STATUSES)
        return deals

    def list(self, request, *args, **kwargs):
        apply_deadlines(self.get_queryset())  # move anything past its deadline on first
        return super().list(request, *args, **kwargs)

    def post(self, request):
        data = CreateDealSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        try:
            deal = services.create_deal(request.user, **data.validated_data)
        except services.DealError as error:
            return rule_error(error)
        return deal_response(request, deal, status.HTTP_201_CREATED)


class DealView(APIView):
    """Base for the views of one of my deals."""

    def deal(self, request, reference):
        return get_object_or_404(my_deals(request.user), reference=reference)


class DealDetailView(DealView):
    def get(self, request, reference):
        return deal_response(request, services.process_if_overdue(self.deal(request, reference)))


class DealCancelView(DealView):
    def post(self, request, reference):
        data = ReasonSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        try:
            deal = services.cancel_deal(request.user, self.deal(request, reference),
                                        data.validated_data.get("reason", ""))
        except services.DealError as error:
            return rule_error(error)
        return deal_response(request, deal)


class DispatchSerializer(serializers.Serializer):
    method = serializers.CharField(max_length=10, error_messages={"blank": "Choose how the item is being delivered."})
    courier = serializers.CharField(max_length=80, required=False, allow_blank=True, trim_whitespace=True)
    tracking_number = serializers.CharField(max_length=80, required=False, allow_blank=True, trim_whitespace=True)
    note = serializers.CharField(max_length=500, required=False, allow_blank=True, trim_whitespace=True)


class DealDispatchView(DealView):
    def post(self, request, reference):
        data = DispatchSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        try:
            deal = services.mark_dispatched(request.user, self.deal(request, reference), **data.validated_data)
        except services.DealError as error:
            return rule_error(error)
        return deal_response(request, deal)


class DealDeliveredView(DealView):
    def post(self, request, reference):
        try:
            deal = services.mark_delivered(request.user, self.deal(request, reference))
        except services.DealError as error:
            return rule_error(error)
        return deal_response(request, deal)


class DealConfirmView(DealView):
    def post(self, request, reference):
        try:
            deal = services.confirm_receipt(request.user, self.deal(request, reference))
        except services.DealError as error:
            return rule_error(error)
        return deal_response(request, deal)


class DealRefundView(DealView):
    def post(self, request, reference):
        data = ReasonSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        try:
            deal = services.refund_by_seller(request.user, self.deal(request, reference),
                                             data.validated_data.get("reason", ""))
        except services.DealError as error:
            return rule_error(error)
        return deal_response(request, deal)


def invitation(token):
    return get_object_or_404(
        Transaction.objects.select_related("created_by"),
        Q(invite_token=token) | Q(seller_invite_token=token),
    )


class InvitationView(APIView):
    def get(self, request, token):
        deal = services.process_if_overdue(invitation(token))
        # Someone who already joined is sent to the deal itself.
        if deal.side_of(request.user) and deal.created_by_id != request.user.pk:
            return Response({"reference": deal.reference, "already_joined": True})
        return Response(InvitationSerializer(deal, context={"request": request, "token": token}).data)


class InvitationPreviewView(APIView):
    """For someone who opens an invitation link before signing in, usually
    a seller who got it by email and has no account yet. The token is the
    secret that only the invitation's recipient holds, so it shows enough
    to recognise the deal (who, what, how much), never contact details.
    Link previews in chat apps don't use this: they stay generic
    (config/views.py)."""

    authentication_classes = []
    permission_classes = [AllowAny]

    def get(self, request, token):
        from apps.accounts.models import User

        deal = services.process_if_overdue(invitation(token))
        side = deal.side_for_token(token)
        invite = getattr(deal, "seller_invitation", None)
        emailed = invite is not None and side == Side.SELLER
        inviter = deal.created_by
        return Response({
            "creator_side": deal.creator_side,
            "invited_side": side.value if side else None,
            "inviter": inviter.get_full_name() or "A SafeDeal user",
            "title": deal.title,
            "amount": money(deal.amount),
            "total": money(deal.fees()["buyer_pays"]),
            "is_open": deal.status == S.PENDING_ACCEPTANCE and not deal.is_overdue(),
            "accept_by": deal.accept_by,
            "invitee_first_name": invite.name.split()[0] if emailed and invite.name else "",
            "invitee_email": services._mask_email(invite.email) if emailed else "",
            # Sign in, or sign up? Only for the person the email was sent to.
            "has_account": bool(emailed and User.objects.filter(email__iexact=invite.email).exists()),
        })


class InvitationAcceptView(APIView):
    def post(self, request, token):
        try:
            deal = services.accept_invitation(request.user, invitation(token), token)
        except services.DealError as error:
            return rule_error(error)
        return deal_response(request, deal)


class InvitationDeclineView(APIView):
    def post(self, request, token):
        data = ReasonSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        try:
            services.decline_invitation(request.user, invitation(token), token,
                                        data.validated_data.get("reason", ""))
        except services.DealError as error:
            return rule_error(error)
        return Response({"detail": "You declined this deal. The other people on it can see that it was declined."})


# --- Personal links (sharing.py) ----------------------------------------------------

class MyShareLinkView(APIView):
    def get(self, request):
        return Response({
            "kind": sharing.link_kind(request.user),
            "url": sharing.share_url(request.user),
            "code": sharing.share_code(request.user),
            "profile": sharing.public_profile(request.user),
            "friends_joined": sharing.referral_count(request.user),
        })


def link_owner(code, deal_links_only=True):
    owner = sharing.owner_of(code, deal_links_only)
    if owner is None:
        from django.http import Http404

        raise Http404
    return owner


class ShareLinkView(APIView):
    """Public: anyone with the link sees whose it is, signed in or not."""

    permission_classes = [AllowAny]

    def get(self, request, code):
        owner = link_owner(code, deal_links_only=False)
        data = {"kind": sharing.link_kind(owner), "profile": sharing.public_profile(owner)}
        if request.user.is_authenticated:
            data["blocked_reason"] = sharing.check_can_start(request.user, owner)
        return Response(data)


class ShareLinkDealView(APIView):
    def post(self, request, code):
        owner = link_owner(code)
        data = CreateDealSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        try:
            deal = sharing.start_deal(request.user, owner, **data.validated_data)
        except services.DealError as error:
            return rule_error(error)
        return deal_response(request, deal, status.HTTP_201_CREATED)
