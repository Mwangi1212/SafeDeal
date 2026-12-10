"""Personal links for sellers and agents ("Share my link" in the sidebar).

A seller or agent shares one link, /pay/<code>, wherever they sell: their
WhatsApp status, Instagram bio, a Jiji or Facebook Marketplace listing. It
works for any number of buyers, unlike a deal's invitation link, which is
used once.

A buyer who opens it signs in (or signs up) and fills in what they are
buying and the price. That starts a protected deal:

  seller's link  the buyer is on the deal and it is sent straight to that
                 seller, who reviews the terms and accepts or declines on the
                 deal page (no second link needed).
  agent's link   the agent arranged it and the buyer has already joined; the
                 agent then sends the seller their invitation link as usual.

Buyers don't need a link at all: they can also create deals themselves.
"""
import secrets

from django.conf import settings
from django.db import IntegrityError
from django.db import transaction as db_transaction

from apps.accounts.models import User
from apps.notifications.services import Kind as NotifyKind
from apps.notifications.services import notify

from . import services
from .models import CreatorRole, Side, Transaction, TransactionEvent, new_invite_token

Action = TransactionEvent.Action
# Short and easy to read aloud: no 0/O, 1/I/L.
CODE_ALPHABET = "abcdefghjkmnpqrstuvwxyz23456789"
SHARING_ROLES = (User.Role.SELLER, User.Role.AGENT)


def can_share(user):
    return user.role in SHARING_ROLES


def share_code(user):
    """The user's personal link code, created the first time it's needed."""
    if user.share_code:
        return user.share_code
    for _ in range(5):
        code = "".join(secrets.choice(CODE_ALPHABET) for _ in range(8))
        try:
            with db_transaction.atomic():
                User.objects.filter(pk=user.pk, share_code__isnull=True).update(share_code=code)
        except IntegrityError:  # someone else already has this code: try another
            continue
        user.refresh_from_db(fields=["share_code"])
        return user.share_code
    raise RuntimeError("Could not create a share code.")


def share_url(user):
    return f"{settings.SITE_URL}/pay/{share_code(user)}"


def owner_of(code):
    """The active seller or agent a personal link belongs to, or None."""
    return User.objects.filter(share_code=code, is_active=True, role__in=SHARING_ROLES).first()


def public_profile(owner):
    """What anyone opening the link sees: name, role and a count of deals
    completed through SafeDeal. Never email, phone or anything private."""
    completed = Transaction.objects.filter(status="completed").filter(
        **({"seller": owner} if owner.role == User.Role.SELLER else {"created_by": owner}),
    ).count()
    return {
        "name": owner.get_full_name() or "SafeDeal user",
        "role": owner.role,
        "role_label": "Seller" if owner.role == User.Role.SELLER else "Agent",
        "member_since": owner.date_joined.date(),
        "completed_deals": completed,
    }


def check_can_start(buyer, owner):
    """Why this person can't start a deal from this link, or None."""
    if buyer.pk == owner.pk:
        return "This is your own link. Share it with buyers."
    if buyer.role != User.Role.BUYER:
        return "Only buyer accounts can start a deal from this link."
    return None


@db_transaction.atomic
def start_deal(buyer, owner, **terms):
    """A buyer starts a protected deal from a seller's or agent's link."""
    problem = check_can_start(buyer, owner)
    if problem:
        raise services.DealError(problem)
    clean = services.clean_terms(**terms)
    name = buyer.get_full_name() or "A buyer"
    if owner.role == User.Role.SELLER:
        deal = Transaction.objects.create(
            **clean, created_by=buyer, creator_side=CreatorRole.BUYER, buyer=buyer, invited_user=owner,
        )
        services._event(deal, Action.CREATED, buyer, to_status=deal.status,
                        note=f"Created by the buyer from {owner.get_full_name() or 'the seller'}'s SafeDeal link.")
        notify(owner, NotifyKind.DEAL, f"New deal from {name}: {deal.title}",
               "A buyer used your SafeDeal link. Review the terms and accept or decline.", f"/transactions/{deal.reference}")
    else:
        deal = Transaction.objects.create(
            **clean, created_by=owner, creator_side=CreatorRole.AGENT, buyer=buyer,
            seller_invite_token=new_invite_token(),
        )
        services._event(deal, Action.CREATED, buyer, to_status=deal.status,
                        note="Requested by the buyer through the agent's SafeDeal link.")
        services._event(deal, Action.ACCEPTED, buyer, note="Accepted by the buyer. Waiting for the seller.")
        notify(owner, NotifyKind.DEAL, f"New deal request from {name}: {deal.title}",
               "A buyer used your SafeDeal link. Send the seller their invitation link from the deal page.",
               f"/transactions/{deal.reference}")
    return deal


def is_invited_seller(user, deal):
    """True for the seller a link-started deal was sent to, until they answer."""
    return deal.invited_user_id == user.pk and deal.seller_id is None and deal.invited_side == Side.SELLER
