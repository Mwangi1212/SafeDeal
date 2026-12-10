"""Wallet rules: the only code that writes to the ledger.

What each event does to the accounts (see models.py for the accounts):

  Buyer's M-Pesa payment succeeds
    payment_received     mpesa -X            incoming(buyer) +X
    funds_protected      incoming(buyer) -X  escrow(buyer, deal) +X
  Buyer's payment fails or is cancelled (or a deposit does)
    payment_failed       (no money moves; recorded for the history)
  Deposit: the user tops up their wallet by M-Pesa
    deposit_received     mpesa -D            available(user) +D
  Buyer pays a deal from their wallet balance
    paid_from_wallet     available(buyer) -X escrow(buyer, deal) +X
  Deal completes: release (buyer confirmed, inspection ended, or dispute decided)
    release_initiated    escrow -X           release_pending(seller) +S, fees_pending +F
    release_confirmed    release_pending -S  available(seller) +S
    fee_charged          fees_pending -F     fees +F
  Deal refunded
    refund_initiated     escrow -X           refund_pending(buyer) +X
    refund_confirmed     refund_pending -X   available(buyer) +X
  Withdrawal to the user's own M-Pesa number
    withdrawal_initiated available -W        withdrawal_pending +W
    withdrawal_confirmed withdrawal_pending -W  mpesa +W
    withdrawal_failed    withdrawal_pending -W  available +W   (money returned)

X = what the buyer paid, S = what the seller receives, F = SafeDeal's fee.

Rules this enforces:
  * A buyer's payment never becomes the seller's available balance directly:
    it is protected (escrow) until the deal is settled.
  * Only "available" money can be withdrawn, and only to the user's own
    registered phone number. Protected, pending and withdrawing money can't.
  * No request from the browser sets an amount on the ledger except a
    withdrawal, which is checked against the ledger under a lock.

Settlement provider: a release or refund is "initiated", then "confirmed"
by the settlement step (settle_payout). In this version that step is a
simulated provider that confirms at once; the two journals keep the record
honest and leave room for a real provider that confirms later.
"""
import logging
import secrets
from decimal import Decimal

from django.core.exceptions import ValidationError
from django.db import transaction as db_transaction
from django.db.models import Q, Sum
from django.utils import timezone

from apps.accounts.models import User
from apps.notifications.services import Kind as NotifyKind
from apps.notifications.services import notify

from .models import Account, Journal, LedgerEntry

logger = logging.getLogger(__name__)
Kind = Journal.Kind
MIN_WITHDRAWAL = Decimal("10")  # the smallest amount M-Pesa B2C sends


class WalletError(Exception):
    """A wallet rule was broken. The message is safe to show to the user."""


def _money(value):
    return f"KES {value:,.0f}"


def post(kind, lines, *, deal=None, payment=None, payout=None, user=None, memo=""):
    """Write one journal. `lines` are (account, user, deal, amount) tuples
    whose amounts must add up to zero."""
    total = sum((Decimal(amount) for _, _, _, amount in lines), Decimal("0"))
    if total != 0:
        raise ValueError(f"Ledger journal {kind} does not balance ({total}).")
    journal = Journal.objects.create(
        kind=kind, transaction=deal, payment=payment, payout=payout, user=user, memo=memo[:300],
    )
    LedgerEntry.objects.bulk_create([
        LedgerEntry(journal=journal, account=account, user=owner, transaction=line_deal, amount=amount)
        for account, owner, line_deal, amount in lines if Decimal(amount) != 0
    ])
    return journal


def balance(user, account, deal=None):
    entries = LedgerEntry.objects.filter(account=account)
    entries = entries.filter(user=user) if user is not None else entries.filter(user__isnull=True)
    if deal is not None:
        entries = entries.filter(transaction=deal)
    return entries.aggregate(total=Sum("amount"))["total"] or Decimal("0")


def escrow_of(deal):
    """Money protected on this deal right now."""
    return LedgerEntry.objects.filter(account=Account.ESCROW, transaction=deal).aggregate(
        total=Sum("amount"))["total"] or Decimal("0")


# --- Paying in (called by apps.payments) -------------------------------------------

def record_payment(payment, deal):
    """A successful payment: received, then protected on its deal."""
    buyer, amount = payment.payer, payment.amount
    receipt = f" M-Pesa receipt {payment.mpesa_receipt}." if payment.mpesa_receipt else ""
    post(Kind.PAYMENT_RECEIVED, [
        (Account.MPESA, None, None, -amount),
        (Account.INCOMING, buyer, deal, amount),
    ], deal=deal, payment=payment, memo=f"{_money(amount)} received by M-Pesa.{receipt}")
    post(Kind.FUNDS_PROTECTED, [
        (Account.INCOMING, buyer, deal, -amount),
        (Account.ESCROW, buyer, deal, amount),
    ], deal=deal, payment=payment, memo=f"{_money(amount)} held by SafeDeal for {deal.reference}.")


def record_late_payment(payment, deal):
    """Money that arrived after the deal had closed: it is the buyer's, so
    it goes to their available balance instead of a deal."""
    buyer, amount = payment.payer, payment.amount
    post(Kind.PAYMENT_RECEIVED, [
        (Account.MPESA, None, None, -amount),
        (Account.INCOMING, buyer, deal, amount),
    ], deal=deal, payment=payment, memo=f"{_money(amount)} received after {deal.reference} had closed.")
    post(Kind.LATE_PAYMENT_CREDITED, [
        (Account.INCOMING, buyer, deal, -amount),
        (Account.AVAILABLE, buyer, None, amount),
    ], deal=deal, payment=payment, memo="The deal was already closed, so the money was added to your wallet.")
    notify(buyer, NotifyKind.WALLET, f"{_money(amount)} added to your wallet",
           f"Your payment for {deal.title} arrived after the deal had closed. You can withdraw it.", "/wallet")


def record_deposit(payment):
    """A deposit arrived: it goes straight to the user's available balance."""
    user, amount = payment.payer, payment.amount
    receipt = f" M-Pesa receipt {payment.mpesa_receipt}." if payment.mpesa_receipt else ""
    post(Kind.DEPOSIT_RECEIVED, [
        (Account.MPESA, None, None, -amount),
        (Account.AVAILABLE, user, None, amount),
    ], payment=payment, user=user, memo=f"{_money(amount)} added from M-Pesa.{receipt}")
    notify(user, NotifyKind.WALLET, f"{_money(amount)} added to your wallet",
           "Your M-Pesa deposit arrived. You can use it to pay for deals or withdraw it.", "/wallet")


def record_wallet_payment(payment, deal):
    """The buyer paid a deal from their available balance: the money moves
    to the deal's protected funds. The caller holds the buyer's row lock
    and checked the balance."""
    buyer, amount = payment.payer, payment.amount
    post(Kind.PAID_FROM_WALLET, [
        (Account.AVAILABLE, buyer, None, -amount),
        (Account.ESCROW, buyer, deal, amount),
    ], deal=deal, payment=payment, memo=f"{_money(amount)} from your wallet, held by SafeDeal for {deal.reference}.")


def record_payment_failed(payment, deal):
    post(Kind.PAYMENT_FAILED, [], deal=deal, payment=payment, user=payment.payer,
         memo=(payment.result_desc or "The M-Pesa payment did not go through.")[:300])


# --- Settling a deal (called by apps.transactions) ---------------------------------

def _settlement(deal, kind, recipient, amount):
    from apps.payments.models import Payout, Provider

    return Payout.objects.create(
        transaction=deal, kind=kind, recipient=recipient, amount=amount, provider=Provider.WALLET,
    )


def initiate_release(deal):
    """The deal is done: move its protected money towards the seller's
    wallet, and SafeDeal's fee towards SafeDeal. The caller holds the deal's
    row lock and has moved the deal to "release pending"."""
    held = escrow_of(deal)
    seller_amount = min(deal.fees()["seller_receives"], held)
    fee = held - seller_amount
    payout = _settlement(deal, "release", deal.seller, seller_amount)
    post(Kind.RELEASE_INITIATED, [
        (Account.ESCROW, deal.buyer, deal, -held),
        (Account.RELEASE_PENDING, deal.seller, deal, seller_amount),
        (Account.FEES_PENDING, None, deal, fee),
    ], deal=deal, payout=payout, memo=f"{_money(seller_amount)} on its way to the seller's wallet.")
    return settle_payout(payout)


def initiate_refund(deal):
    """Give the buyer back everything held on the deal, fee included."""
    held = escrow_of(deal)
    payout = _settlement(deal, "refund", deal.buyer, held)
    post(Kind.REFUND_INITIATED, [
        (Account.ESCROW, deal.buyer, deal, -held),
        (Account.REFUND_PENDING, deal.buyer, deal, held),
    ], deal=deal, payout=payout, memo=f"{_money(held)} on its way back to the buyer's wallet.")
    return settle_payout(payout)


def settle_payout(payout):
    """The settlement provider confirms a release or refund. Simulated: it
    confirms at once. Only then is the money available and the deal closed."""
    from apps.payments.models import Payout
    from apps.transactions import services as deals

    payout = Payout.objects.select_for_update().get(pk=payout.pk)
    if payout.status != Payout.Status.PENDING:
        return payout
    deal = deals.lock_deal(payout.transaction)
    payout.status = Payout.Status.SUCCESS
    payout.mpesa_receipt = "SET" + secrets.token_hex(4).upper()  # settlement reference
    payout.result_desc = "Confirmed by the simulated settlement provider."
    payout.completed_at = timezone.now()
    payout.save()

    if payout.kind == Payout.Kind.RELEASE:
        post(Kind.RELEASE_CONFIRMED, [
            (Account.RELEASE_PENDING, deal.seller, deal, -payout.amount),
            (Account.AVAILABLE, deal.seller, None, payout.amount),
        ], deal=deal, payout=payout, memo=f"{_money(payout.amount)} added to the seller's wallet.")
        fee = LedgerEntry.objects.filter(account=Account.FEES_PENDING, transaction=deal).aggregate(
            total=Sum("amount"))["total"] or Decimal("0")
        if fee:
            post(Kind.FEE_CHARGED, [
                (Account.FEES_PENDING, None, deal, -fee),
                (Account.FEES, None, deal, fee),
            ], deal=deal, memo=f"SafeDeal fee of {_money(fee)} ({deal.get_fee_payer_display().lower()}).")
        note = f"{_money(payout.amount)} added to the seller's SafeDeal wallet (reference {payout.mpesa_receipt})."
        deals.mark_completed(deal, note)
        notify(deal.seller, NotifyKind.WALLET, f"{_money(payout.amount)} added to your wallet",
               f"Payment released for {deal.title}. You can withdraw it to M-Pesa.", "/wallet")
    else:
        post(Kind.REFUND_CONFIRMED, [
            (Account.REFUND_PENDING, deal.buyer, deal, -payout.amount),
            (Account.AVAILABLE, deal.buyer, None, payout.amount),
        ], deal=deal, payout=payout, memo=f"{_money(payout.amount)} refunded to the buyer's wallet.")
        deals.mark_refunded(deal, f"{_money(payout.amount)} refunded to the buyer's SafeDeal wallet "
                                  f"(reference {payout.mpesa_receipt}).")
        notify(deal.buyer, NotifyKind.WALLET, f"{_money(payout.amount)} refunded to your wallet",
               f"Refund for {deal.title}. You can withdraw it to M-Pesa.", "/wallet")
    return payout


# --- Withdrawals -------------------------------------------------------------------

def check_can_withdraw(user, amount=None):
    """Why this user can't withdraw (this amount), or None."""
    from apps.payments import mpesa

    try:
        mpesa.msisdn(user.phone_number)
    except mpesa.MpesaError:
        return "Add a Kenyan M-Pesa number to your profile to withdraw."
    available = balance(user, Account.AVAILABLE)
    if available < MIN_WITHDRAWAL:
        return f"You need at least {_money(MIN_WITHDRAWAL)} available to withdraw."
    if amount is not None:
        if amount < MIN_WITHDRAWAL:
            return f"The smallest withdrawal is {_money(MIN_WITHDRAWAL)}."
        if amount > available:
            return f"You can withdraw at most {_money(available)}: that is your available balance."
    return None


def withdraw(user, amount):
    """Send `amount` of the user's available balance to their own M-Pesa
    number. Protected and pending money can never be withdrawn."""
    from apps.payments import services as payments
    from apps.payments.models import Payout, Provider

    try:
        amount = Decimal(str(amount))
    except Exception:
        raise WalletError("Enter the amount as a number, for example 1500.") from None
    if amount != amount.to_integral_value() or amount <= 0:
        raise WalletError("Enter a whole number of shillings.")

    with db_transaction.atomic():
        # Lock the user's row: two withdrawals at once can't both pass the check.
        user = User.objects.select_for_update().get(pk=user.pk)
        problem = check_can_withdraw(user, amount)
        if problem:
            raise WalletError(problem)
        payout = Payout.objects.create(
            kind=Payout.Kind.WITHDRAWAL, recipient=user, amount=amount, phone_number=user.phone_number,
            provider=payments.payout_mode(),
        )
        post(Kind.WITHDRAWAL_INITIATED, [
            (Account.AVAILABLE, user, None, -amount),
            (Account.WITHDRAWAL_PENDING, user, None, amount),
        ], payout=payout, memo=f"{_money(amount)} to your M-Pesa number.")
        if payout.provider == Provider.SIMULATED:
            payments.finish_payout(payout, success=True, receipt="SIM" + secrets.token_hex(4).upper(),
                                   result_desc="Simulated withdrawal.")
        elif payout.provider == Provider.MPESA:
            db_transaction.on_commit(lambda: payments.send_payout(payout.pk))
        else:
            logger.warning("Withdrawal %s (KES %s) is waiting for staff to send it.", payout.reference, amount)
    payout.refresh_from_db()
    return payout


def finish_withdrawal(payout, success):
    """Record M-Pesa's (or staff's) answer for a withdrawal. The caller
    (payments.finish_payout) holds the payout's lock and saved its status."""
    user, amount = payout.recipient, payout.amount
    if success:
        receipt = f" M-Pesa receipt {payout.mpesa_receipt}." if payout.mpesa_receipt else ""
        post(Kind.WITHDRAWAL_CONFIRMED, [
            (Account.WITHDRAWAL_PENDING, user, None, -amount),
            (Account.MPESA, None, None, amount),
        ], payout=payout, memo=f"{_money(amount)} sent to your M-Pesa.{receipt}")
        notify(user, NotifyKind.WALLET, f"{_money(amount)} sent to your M-Pesa", receipt.strip(), "/wallet")
    else:
        post(Kind.WITHDRAWAL_FAILED, [
            (Account.WITHDRAWAL_PENDING, user, None, -amount),
            (Account.AVAILABLE, user, None, amount),
        ], payout=payout, memo="M-Pesa could not send it, so the money is back in your available balance.")
        notify(user, NotifyKind.WALLET, "Withdrawal failed",
               f"{_money(amount)} is back in your available balance. Please try again.", "/wallet")


# --- Reversals (staff send an M-Pesa payment back) --------------------------------

def start_reversal(payout):
    """Set the money aside while M-Pesa reverses the payment. The caller
    holds the payer's row lock and checked their available balance."""
    user, amount = payout.recipient, payout.amount
    post(Kind.REVERSAL_INITIATED, [
        (Account.AVAILABLE, user, None, -amount),
        (Account.WITHDRAWAL_PENDING, user, None, amount),
    ], payout=payout, payment=payout.reverses,
        memo=f"{_money(amount)} going back to the M-Pesa number it came from. {payout.reason}".strip()[:300])


def finish_reversal(payout, success):
    """Record M-Pesa's (or staff's) answer for a reversal. The caller
    (payments.finish_payout) holds the payout's lock and saved its status."""
    user, amount = payout.recipient, payout.amount
    if success:
        receipt = f" M-Pesa receipt {payout.mpesa_receipt}." if payout.mpesa_receipt else ""
        post(Kind.REVERSAL_CONFIRMED, [
            (Account.WITHDRAWAL_PENDING, user, None, -amount),
            (Account.MPESA, None, None, amount),
        ], payout=payout, payment=payout.reverses, memo=f"{_money(amount)} reversed to your M-Pesa.{receipt}")
        notify(user, NotifyKind.WALLET, f"{_money(amount)} reversed to your M-Pesa",
               (payout.reason or receipt.strip())[:200], "/wallet")
    else:
        post(Kind.REVERSAL_FAILED, [
            (Account.WITHDRAWAL_PENDING, user, None, -amount),
            (Account.AVAILABLE, user, None, amount),
        ], payout=payout, payment=payout.reverses,
            memo="M-Pesa could not reverse it, so the money is back in your available balance.")


# --- What the wallet page shows ----------------------------------------------------

def summary(user):
    """Every figure on the wallet page, all calculated from the ledger."""
    from apps.transactions.models import Transaction

    def total(account, **filters):
        return LedgerEntry.objects.filter(user=user, account=account, **filters).aggregate(
            t=Sum("amount"))["t"] or Decimal("0")

    def journal_total(kind, account):
        return LedgerEntry.objects.filter(
            journal__kind=kind, user=user, account=account, amount__gt=0,
        ).aggregate(t=Sum("amount"))["t"] or Decimal("0")

    # Money held on deals where I am the seller: what I'll receive once released.
    incoming = Decimal("0")
    selling = Transaction.objects.filter(seller=user, ledger_entries__account=Account.ESCROW).distinct()
    for deal in selling:
        if escrow_of(deal) > 0:
            incoming += deal.fees()["seller_receives"]

    completed = Transaction.objects.filter(Q(buyer=user) | Q(seller=user), status="completed")
    fees_paid = Decimal("0")
    for deal in completed:
        fees = deal.fees()
        fees_paid += fees["buyer_fee"] if deal.buyer_id == user.pk else fees["seller_fee"]

    return {
        "available": total(Account.AVAILABLE),
        "protected": total(Account.ESCROW),          # my money held on deals I'm buying
        "incoming_protected": incoming,                # held for me on deals I'm selling
        "pending_releases": total(Account.RELEASE_PENDING),
        "pending_refunds": total(Account.REFUND_PENDING),
        "withdrawing": total(Account.WITHDRAWAL_PENDING),
        "released_to_me": journal_total(Kind.RELEASE_CONFIRMED, Account.AVAILABLE),
        "refunds_received": journal_total(Kind.REFUND_CONFIRMED, Account.AVAILABLE),
        "deposited": journal_total(Kind.DEPOSIT_RECEIVED, Account.AVAILABLE),
        "withdrawn": -(LedgerEntry.objects.filter(
            journal__kind=Kind.WITHDRAWAL_CONFIRMED, user=user, account=Account.WITHDRAWAL_PENDING,
        ).aggregate(t=Sum("amount"))["t"] or Decimal("0")),
        "fees_paid": fees_paid,
        "completed_count": completed.count(),
        "completed_value": completed.aggregate(t=Sum("amount"))["t"] or Decimal("0"),
        "withdraw_blocked_reason": check_can_withdraw(user),
        "min_withdrawal": MIN_WITHDRAWAL,
        "min_deposit": payments_limits()[0],
        "max_deposit": payments_limits()[1],
    }


def payments_limits():
    from apps.payments.services import MAX_DEPOSIT, MIN_DEPOSIT

    return MIN_DEPOSIT, MAX_DEPOSIT


def history(user):
    """Journals that touch this user's money, or are about them, newest first."""
    return (
        Journal.objects.filter(Q(entries__user=user) | Q(user=user))
        .distinct()
        .select_related("transaction")
        .prefetch_related("entries")
        .order_by("-created_at", "-pk")
    )


def assert_ledger_balances():
    """For checks: the whole ledger adds up to zero."""
    total = LedgerEntry.objects.aggregate(t=Sum("amount"))["t"] or Decimal("0")
    if total != 0:
        raise ValidationError(f"The ledger does not balance: {total}.")
