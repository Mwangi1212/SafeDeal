"""Business rules for disputes. The only code that changes a dispute.

  open_dispute      buyer or seller, on a deal whose payment is
                    secured and not yet released. Freezes the deal ("disputed").
  add_message       either side, while the dispute is active; staff via admin.
  start_review      staff: the dispute is being looked at.
  resolve           staff: refund the buyer, or release the payment to the seller.

Each step notifies the people who need to know.
"""
from django.db import transaction as db_transaction
from django.utils import timezone

from apps.notifications.services import Kind, notify_many
from apps.transactions import services as deals
from apps.transactions.models import TransactionStatus

from .models import (
    Dispute,
    DisputeMessage,
    DisputeStatus,
    DesiredOutcome,
    DisputeReason,
)


class DisputeError(Exception):
    """A rule was broken. The message is safe to show to the user."""


def _link(dispute):
    return f"/disputes/{dispute.reference}"


def _parties(deal):
    return [deal.buyer, deal.seller]


def _side_label(side):
    return "buyer" if side == "buyer" else "seller"


def check_can_open(user, deal):
    """Why this user can't open a dispute on this deal, or None if they can."""
    side = deal.side_of(user)
    if not side:
        return "Only the buyer or the seller can open a dispute on this deal."
    if getattr(deal, "dispute", None) is not None:  # reverse one-to-one; missing = none yet
        return "A dispute has already been opened on this deal."
    if not deal.can_move_to(TransactionStatus.DISPUTED):
        if deal.status in {TransactionStatus.PENDING_ACCEPTANCE, TransactionStatus.AWAITING_PAYMENT}:
            return "A dispute can be opened once the payment is secured. Before that, you can cancel the deal."
        return "This deal is closed, so a dispute can no longer be opened."
    return None


def open_dispute(user, deal, *, reason, description, desired_outcome):
    if reason not in DisputeReason.values:
        raise DisputeError("Choose what went wrong.")
    if desired_outcome not in DesiredOutcome.values:
        raise DisputeError("Choose the outcome you are asking for.")
    description = description.strip()
    if len(description) < 20:
        raise DisputeError("Describe what happened in a few sentences (at least 20 characters).")

    with db_transaction.atomic():
        deal = deals.lock_deal(deal)
        problem = check_can_open(user, deal)
        if problem:
            raise DisputeError(problem)
        side = deal.side_of(user)
        dispute = Dispute.objects.create(
            transaction=deal,
            opened_by=user,
            opened_by_side=side,
            reason=reason,
            description=description,
            desired_outcome=desired_outcome,
            deal_status_at_opening=deal.status,
        )
        deals.mark_disputed(
            deal, user,
            f"Dispute {dispute.reference} opened by the {_side_label(side)}: {dispute.get_reason_display()}.",
        )
        DisputeMessage.objects.create(
            dispute=dispute, author_role=DisputeMessage.Author.SYSTEM,
            body="The payment is frozen until SafeDeal decides. Both sides can add information here. "
                 "Keep all communication about this deal in this thread.",
        )
        notify_many(
            _parties(deal), Kind.DISPUTE, f"A dispute was opened on: {deal.title}",
            f"The {_side_label(side)} says: {dispute.get_reason_display()}. The payment is frozen "
            "until SafeDeal decides. Add your side of the story.",
            _link(dispute), exclude=user,
        )
    return dispute


def add_message(user, dispute, body):
    body = body.strip()
    if not body:
        raise DisputeError("Write a message first.")
    deal = dispute.transaction
    side = deal.side_of(user)
    if not side:
        raise DisputeError("Only the buyer or the seller can write here.")
    if not dispute.is_active:
        raise DisputeError("This dispute is resolved, so the thread is closed.")
    message = DisputeMessage.objects.create(dispute=dispute, author=user, author_role=side, body=body)
    notify_many(
        _parties(deal), Kind.DISPUTE, f"New message in dispute {dispute.reference}",
        f"The {_side_label(side)} added a message.", _link(dispute), exclude=user,
    )
    return message


def _locked(dispute):
    return Dispute.objects.select_for_update().get(pk=dispute.pk)


@db_transaction.atomic
def staff_message(dispute, staff_user, body):
    body = body.strip()
    if not body:
        raise DisputeError("Write a message first.")
    message = DisputeMessage.objects.create(
        dispute=dispute, author=staff_user, author_role=DisputeMessage.Author.STAFF, body=body,
    )
    notify_many(_parties(dispute.transaction), Kind.DISPUTE,
                f"SafeDeal replied in dispute {dispute.reference}", body[:200], _link(dispute))
    return message


@db_transaction.atomic
def start_review(dispute, staff_user):
    dispute = _locked(dispute)
    if dispute.status != DisputeStatus.OPEN:
        raise DisputeError("Only an open dispute can be moved to review.")
    dispute.status = DisputeStatus.UNDER_REVIEW
    dispute.save(update_fields=["status", "updated_at"])
    DisputeMessage.objects.create(
        dispute=dispute, author=staff_user, author_role=DisputeMessage.Author.SYSTEM,
        body="A SafeDeal reviewer is now looking at this dispute.",
    )
    notify_many(_parties(dispute.transaction), Kind.DISPUTE,
                f"Your dispute {dispute.reference} is under review", "", _link(dispute))
    return dispute


@db_transaction.atomic
def resolve(dispute, staff_user, *, refund, note):
    """refund=True: the buyer gets the money back. False: the seller is paid."""
    note = note.strip()
    if not note:
        raise DisputeError("Explain the decision to both sides.")
    dispute = _locked(dispute)
    if not dispute.is_active:
        raise DisputeError("This dispute is already resolved.")
    deal = deals.lock_deal(dispute.transaction)
    deals.settle_dispute(deal, staff_user, refund=refund, note=f"Dispute {dispute.reference} resolved: {note}")

    dispute.status = DisputeStatus.RESOLVED_REFUND if refund else DisputeStatus.RESOLVED_RELEASE
    dispute.resolution_note = note
    dispute.resolved_by = staff_user
    dispute.resolved_at = timezone.now()
    dispute.save()
    DisputeMessage.objects.create(
        dispute=dispute, author=staff_user, author_role=DisputeMessage.Author.SYSTEM,
        body=f"Decision: {dispute.get_status_display()}. {note}",
    )
    notify_many(_parties(deal), Kind.DISPUTE, f"Decision on dispute {dispute.reference}",
                dispute.get_status_display(), _link(dispute))
    return dispute
