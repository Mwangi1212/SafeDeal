"""Business rules for deals. The only code that changes a deal's status.

Deadlines are data: a deal past its deadline is closed the next time anyone
looks at it (expire_if_overdue), and the expire_transactions management
command closes the rest. No scheduler is needed for correctness.
"""
import logging
from datetime import timedelta
from decimal import Decimal, InvalidOperation

from django.conf import settings
from django.db import transaction as db_transaction
from django.utils import timezone

from apps.accounts.models import User

from .models import (
    FeePayer,
    Side,
    Transaction,
    TransactionEvent,
    TransactionStatus,
    fee_breakdown,
)

logger = logging.getLogger(__name__)
Action = TransactionEvent.Action
Status = TransactionStatus


class DealError(Exception):
    """A rule was broken. The message is safe to show to the user."""


def rules():
    """The current limits and deadlines, for the frontend's form and help text."""
    return {
        "currency": "KES",
        "fee_percent": settings.TRANSACTION_FEE_PERCENT,
        "min_amount": settings.TRANSACTION_MIN_AMOUNT,
        "max_amount": settings.TRANSACTION_MAX_AMOUNT,
        "accept_hours": settings.TRANSACTION_ACCEPT_HOURS,
        "pay_hours": settings.TRANSACTION_PAY_HOURS,
        "dispatch_days_min": settings.TRANSACTION_DISPATCH_DAYS_MIN,
        "dispatch_days_max": settings.TRANSACTION_DISPATCH_DAYS_MAX,
        "fee_payers": [{"value": v, "label": label} for v, label in FeePayer.choices],
        "demo_mode": True,
    }


# --- Internal helpers -------------------------------------------------------

def _event(deal, action, actor=None, *, from_status="", to_status="", note=""):
    TransactionEvent.objects.create(
        transaction=deal, action=action, actor=actor,
        from_status=from_status, to_status=to_status, note=note[:500],
    )


def _transition(deal, new_status, actor, action, note=""):
    old = deal.status
    if not deal.can_move_to(new_status):
        raise DealError(
            f"A deal that is {deal.get_status_display().lower()} "
            f"cannot become {Status(new_status).label.lower()}."
        )
    deal.status = new_status
    if new_status in {Status.CANCELLED, Status.COMPLETED, Status.REFUNDED}:
        deal.closed_at = timezone.now()
        deal.close_reason = note[:300]
    deal.save()
    _event(deal, action, actor, from_status=old, to_status=new_status, note=note)
    logger.info("Deal %s: %s -> %s (%s)", deal.reference, old, new_status, action)


def _locked(deal):
    """Re-read the deal with a row lock, so two clicks (or two people) can't
    both accept, or accept and cancel, at the same moment."""
    return Transaction.objects.select_for_update().get(pk=deal.pk)


def _user_side(user):
    """Which side a user may take, from their fixed account role."""
    if user.role == User.Role.BUYER:
        return Side.BUYER
    if user.role == User.Role.SELLER:
        return Side.SELLER
    if user.role == User.Role.AGENT:
        raise DealError("Deals arranged by agents are coming soon. For now, deals are between a buyer and a seller.")
    raise DealError("Choose whether you are a buyer or a seller on your profile first.")


def _expire_now(deal):
    note = (
        "The invitation was not accepted in time."
        if deal.status == Status.PENDING_ACCEPTANCE
        else "Payment was not made in time."
    )
    _transition(deal, Status.CANCELLED, None, Action.EXPIRED, note)


def expire_if_overdue(deal):
    """Close a deal whose deadline has passed. Safe to call on every read.
    Returns the (possibly updated) deal."""
    if not deal.is_overdue():
        return deal
    with db_transaction.atomic():
        deal = _locked(deal)
        if deal.is_overdue():  # still overdue after taking the lock
            _expire_now(deal)
    return deal


def expire_overdue_deals():
    """Close every overdue deal. Returns how many were closed."""
    now = timezone.now()
    overdue = Transaction.objects.filter(
        status=Status.PENDING_ACCEPTANCE, accept_by__lte=now,
    ) | Transaction.objects.filter(status=Status.AWAITING_PAYMENT, pay_by__lte=now)
    count = 0
    for deal in overdue:
        before = deal.status
        if expire_if_overdue(deal).status != before:
            count += 1
    return count


def _clean_amount(value):
    try:
        amount = Decimal(str(value)).quantize(Decimal("0.01"))
    except (InvalidOperation, TypeError, ValueError):
        raise DealError("Enter the price as a number, for example 2500.")
    low, high = settings.TRANSACTION_MIN_AMOUNT, settings.TRANSACTION_MAX_AMOUNT
    if amount < low or amount > high:
        raise DealError(f"The price must be between KES {low:,.0f} and KES {high:,.0f}.")
    return amount


# --- User actions -----------------------------------------------------------

@db_transaction.atomic
def create_deal(user, *, title, description, amount, fee_payer, dispatch_days, delivery_notes=""):
    side = _user_side(user)
    amount = _clean_amount(amount)
    if fee_payer not in FeePayer.values:
        raise DealError("Choose who pays the SafeDeal fee.")
    low, high = settings.TRANSACTION_DISPATCH_DAYS_MIN, settings.TRANSACTION_DISPATCH_DAYS_MAX
    if not (low <= int(dispatch_days) <= high):
        raise DealError(f"Dispatch time must be between {low} and {high} days.")

    fee_percent = settings.TRANSACTION_FEE_PERCENT
    deal = Transaction.objects.create(
        title=title.strip(),
        description=description.strip(),
        amount=amount,
        fee_percent=fee_percent,
        fee_payer=fee_payer,
        fee_amount=fee_breakdown(amount, fee_percent, fee_payer)["fee"],
        dispatch_days=int(dispatch_days),
        delivery_notes=delivery_notes.strip(),
        created_by=user,
        creator_side=side,
        buyer=user if side == Side.BUYER else None,
        seller=user if side == Side.SELLER else None,
        accept_by=timezone.now() + timedelta(hours=settings.TRANSACTION_ACCEPT_HOURS),
    )
    _event(deal, Action.CREATED, user, to_status=deal.status,
           note=f"Created by the {side.label.lower()}.")
    return deal


def check_can_respond(user, deal):
    """Why this user can't accept/decline this invitation, or None if they can.
    Used both to enforce the rules and to explain them on the invite page."""
    if deal.status != Status.PENDING_ACCEPTANCE:
        return "This invitation is no longer open."
    if deal.is_overdue():
        return "This invitation has expired."
    if user.pk == deal.created_by_id:
        return "You created this deal. Send the link to the other person."
    try:
        side = _user_side(user)
    except DealError as error:
        return str(error)
    if side != deal.invited_side:
        return (
            f"This deal needs a {deal.invited_side.label.lower()}, "
            f"and your account is a {side.label.lower()} account."
        )
    return None


def accept_invitation(user, deal):
    # Close an expired deal first, in its own step: raising an error below
    # would otherwise undo the expiry along with everything else.
    deal = expire_if_overdue(deal)
    with db_transaction.atomic():
        return _accept(user, _locked(deal))


def _accept(user, deal):
    problem = check_can_respond(user, deal)
    if problem:
        raise DealError(problem)

    now = timezone.now()
    if deal.invited_side == Side.BUYER:
        deal.buyer = user
    else:
        deal.seller = user
    deal.accepted_at = now
    deal.pay_by = now + timedelta(hours=settings.TRANSACTION_PAY_HOURS)
    _transition(deal, Status.AWAITING_PAYMENT, user, Action.ACCEPTED,
                f"Accepted by the {deal.invited_side.label.lower()}.")
    return deal


def decline_invitation(user, deal, reason=""):
    # Declining ends the deal, so it needs the same checks as accepting:
    # someone who merely saw a forwarded link must not be able to kill it.
    deal = expire_if_overdue(deal)
    with db_transaction.atomic():
        return _decline(user, _locked(deal), reason)


def _decline(user, deal, reason):
    problem = check_can_respond(user, deal)
    if problem:
        raise DealError(problem)
    note = f"Declined by the {deal.invited_side.label.lower()}."
    if reason.strip():
        note += f" Reason: {reason.strip()}"
    _transition(deal, Status.CANCELLED, user, Action.DECLINED, note)
    return deal


CANCELLABLE = {Status.PENDING_ACCEPTANCE, Status.AWAITING_PAYMENT}


def check_can_cancel(user, deal):
    if deal.status not in CANCELLABLE:
        return "This deal can no longer be cancelled here. Once payment is secured, use a dispute instead."
    if deal.status == Status.PENDING_ACCEPTANCE and user.pk != deal.created_by_id:
        return "Only the person who created the deal can cancel it before it is accepted."
    if not deal.side_of(user):
        return "Only the buyer or the seller can cancel this deal."
    return None


def cancel_deal(user, deal, reason=""):
    deal = expire_if_overdue(deal)
    with db_transaction.atomic():
        return _cancel(user, _locked(deal), reason)


def _cancel(user, deal, reason):
    problem = check_can_cancel(user, deal)
    if problem:
        raise DealError(problem)
    side = deal.side_of(user)
    note = f"Cancelled by the {side.label.lower()}."
    if reason.strip():
        note += f" Reason: {reason.strip()}"
    _transition(deal, Status.CANCELLED, user, Action.CANCELLED, note)
    return deal
