"""Business rules for money: the buyer paying into escrow, and SafeDeal
paying out of it. The only code that changes a Payment or a Payout.

Paying in (buyer -> SafeDeal):
  1. start_payment() sends an STK Push: the buyer's phone shows an M-Pesa
     PIN prompt for the deal's total.
  2. The result arrives one of two ways, whichever is first:
     - Safaricom calls our callback URL (views.StkCallbackView), or
     - the deal page keeps asking (refresh_payment), and after a few
       seconds we ask Safaricom ourselves (STK Push Query).
  3. finish_payment() records the result. On success the deal moves to
     "payment secured" and the seller's dispatch clock starts.

Paying out (SafeDeal -> seller or buyer):
  create_payout() is called when a deal completes (release to the seller)
  or is refunded (back to the buyer). The B2C request is sent only after
  the database change is saved (on_commit), so a rolled-back decision can
  never send money. Safaricom reports the result to views.B2cResultView.

Modes, chosen from settings (see payment_mode / payout_mode):
  mpesa      Daraja credentials are set: real API calls (sandbox or live).
  simulated  no credentials: test mode, nothing reaches Safaricom.
  manual     (payouts only) STK Push is set up but B2C is not: payouts wait
             for staff to send them and record the M-Pesa receipt in admin.
"""
import logging
import secrets
from decimal import Decimal

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import transaction as db_transaction
from django.utils import timezone

from apps.accounts.phone import normalize_phone
from apps.notifications.services import Kind as NotifyKind
from apps.notifications.services import notify
from apps.transactions import services as deals
from apps.transactions.models import Side, TransactionStatus

from . import mpesa
from .models import Payment, Payout, Provider

logger = logging.getLogger(__name__)

# Ask Safaricom for the result once a prompt is this old (seconds)...
QUERY_AFTER_SECONDS = 10
# ...and give up on it after this long: STK prompts expire on the phone
# after about a minute.
ABANDON_AFTER_SECONDS = 5 * 60


class PaymentError(Exception):
    """A rule was broken or M-Pesa refused. The message is safe to show."""


def payment_mode():
    return Provider.MPESA if mpesa.stk_configured() else Provider.SIMULATED


def payout_mode():
    if mpesa.b2c_configured():
        return Provider.MPESA
    return Provider.MANUAL if mpesa.stk_configured() else Provider.SIMULATED


def callback_url(path):
    return f"{settings.MPESA_CALLBACK_BASE_URL}/api/payments/mpesa/{settings.MPESA_CALLBACK_SECRET}/{path}/"


def _simulated_receipt():
    return "SIM" + secrets.token_hex(4).upper()


def _link(deal):
    return f"/transactions/{deal.reference}"


# --- Paying in ------------------------------------------------------------------

def check_can_pay(user, deal):
    """Why this user can't pay for this deal now, or None if they can."""
    if deal.side_of(user) != Side.BUYER:
        return "Only the buyer pays into this deal."
    if deal.status != TransactionStatus.AWAITING_PAYMENT:
        return "This deal is not waiting for a payment."
    if deal.is_overdue():
        return "The time to pay has passed."
    return None


def pending_payment(deal):
    """The payment the buyer is busy with right now, if any."""
    cutoff = timezone.now() - deals.PAYMENT_GRACE
    return deal.payments.filter(status=Payment.Status.PENDING, created_at__gte=cutoff).first()


def start_payment(user, deal, phone_number):
    """Send the M-Pesa PIN prompt for the deal's total to `phone_number`.
    Returns the Payment (status pending)."""
    try:
        phone = normalize_phone(phone_number)
        mpesa.msisdn(phone)  # must be a Kenyan mobile number
    except ValidationError as error:
        raise PaymentError(error.messages[0]) from None
    except mpesa.MpesaError as error:
        raise PaymentError(str(error)) from None

    deal = deals.process_if_overdue(deal)
    refused = None
    with db_transaction.atomic():
        deal = deals.lock_deal(deal)
        problem = check_can_pay(user, deal)
        if problem:
            raise PaymentError(problem)
        busy = pending_payment(deal)
        if busy:
            return busy  # don't send a second prompt while one is open

        payment = Payment.objects.create(
            transaction=deal, payer=user, phone_number=phone,
            amount=deal.fees()["buyer_pays"], provider=payment_mode(),
        )
        if payment.provider == Provider.MPESA:
            try:
                ids = mpesa.stk_push(
                    phone=phone, amount=payment.amount, account_reference=deal.reference,
                    description="SafeDeal", callback_url=callback_url("stk"),
                )
            except mpesa.MpesaError as error:
                # Keep the failed attempt on record: raise only after saving it.
                refused = str(error)
                payment.status = Payment.Status.FAILED
                payment.result_desc = refused[:255]
                payment.completed_at = timezone.now()
            else:
                payment.merchant_request_id = ids["merchant_request_id"]
                payment.checkout_request_id = ids["checkout_request_id"]
            payment.save()
        logger.info("Payment %s started for deal %s (%s).", payment.reference, deal.reference, payment.provider)
    if refused:
        raise PaymentError(refused)
    return payment


def refresh_payment(payment):
    """If a real M-Pesa payment is still pending after a few seconds, ask
    Safaricom for its result (the callback can't reach a laptop, and can be
    late in production). Returns the up-to-date payment."""
    if not payment.is_pending or payment.provider != Provider.MPESA or not payment.checkout_request_id:
        return payment
    age = (timezone.now() - payment.created_at).total_seconds()
    if age < QUERY_AFTER_SECONDS:
        return payment
    try:
        result = mpesa.stk_query(payment.checkout_request_id)
    except mpesa.MpesaError:
        return payment
    if result is None:
        if age > ABANDON_AFTER_SECONDS:
            return finish_payment(payment, result_code=mpesa.RESULT_TIMEOUT,
                                  result_desc="No answer from M-Pesa. The prompt expired.")
        return payment
    return finish_payment(payment, **result)


def simulate_result(user, payment, approve):
    """Test mode only: stand in for the buyer entering (or refusing) their PIN."""
    if payment.provider != Provider.SIMULATED:
        raise PaymentError("This is a real M-Pesa payment: answer the prompt on your phone.")
    if payment.payer_id != user.pk:
        raise PaymentError("Only the person paying can answer this.")
    if approve:
        return finish_payment(payment, result_code=mpesa.RESULT_SUCCESS, result_desc="Simulated payment approved.",
                              receipt=_simulated_receipt())
    return finish_payment(payment, result_code=mpesa.RESULT_CANCELLED_BY_USER,
                          result_desc="Simulated payment declined.")


@db_transaction.atomic
def finish_payment(payment, *, result_code, result_desc="", receipt="", amount=None):
    """Record M-Pesa's answer. Safe to call more than once for the same
    payment (callback and query can both arrive): only the first counts."""
    payment = Payment.objects.select_for_update().get(pk=payment.pk)
    if not payment.is_pending:
        if receipt and not payment.mpesa_receipt:  # the callback brings the receipt the query lacked
            payment.mpesa_receipt = receipt
            payment.save(update_fields=["mpesa_receipt"])
        return payment

    payment.result_code = result_code
    payment.result_desc = (result_desc or "")[:255]
    payment.mpesa_receipt = receipt or ""
    payment.completed_at = timezone.now()

    if result_code == mpesa.RESULT_SUCCESS and amount is not None and Decimal(str(amount)) != payment.amount:
        # Should never happen: the amount is fixed in our own request.
        logger.error("Payment %s: M-Pesa reports KES %s, expected KES %s.", payment.reference, amount, payment.amount)
        payment.status = Payment.Status.FAILED
        payment.result_desc = f"Amount mismatch: received KES {amount}. Staff will review."[:255]
        payment.save()
        return payment

    if result_code != mpesa.RESULT_SUCCESS:
        payment.status = (Payment.Status.CANCELLED if result_code == mpesa.RESULT_CANCELLED_BY_USER
                          else Payment.Status.FAILED)
        payment.save()
        return payment

    payment.status = Payment.Status.SUCCESS
    payment.save()
    deal = deals.lock_deal(payment.transaction)
    if deal.status == TransactionStatus.AWAITING_PAYMENT:
        deals.payment_secured(deal, payment)
    else:
        # The money arrived after the deal was closed (or a second payment
        # went through). It isn't SafeDeal's to keep: send it back.
        logger.warning("Payment %s arrived for deal %s in status %s; returning it.",
                       payment.reference, deal.reference, deal.status)
        create_payout(deal, kind=Payout.Kind.RETURN, amount=payment.amount, recipient=payment.payer,
                      phone=payment.phone_number)
    return payment


# --- Paying out -----------------------------------------------------------------

def create_payout(deal, *, kind, amount=None, recipient=None, phone=None):
    """Queue money out of escrow. Called inside the database transaction
    that closes (or refunds) the deal."""
    fees = deal.fees()
    if kind == Payout.Kind.RELEASE:
        recipient, amount = deal.seller, fees["seller_receives"]
    elif kind == Payout.Kind.REFUND:
        # The buyer gets back everything they paid, fee included.
        recipient, amount = deal.buyer, fees["buyer_pays"]
    payout = Payout.objects.create(
        transaction=deal, kind=kind, recipient=recipient, amount=amount,
        phone_number=phone or recipient.phone_number or "", provider=payout_mode(),
    )
    if payout.provider == Provider.SIMULATED:
        finish_payout(payout, success=True, receipt=_simulated_receipt(), result_desc="Simulated payout.")
    elif payout.provider == Provider.MPESA:
        db_transaction.on_commit(lambda: send_payout(payout.pk))
    else:
        logger.warning("Payout %s (KES %s) is waiting for staff to send it.", payout.reference, payout.amount)
    return payout


def send_payout(payout_id):
    """Send a queued payout through M-Pesa B2C. Runs after the deal's change
    is saved. On failure the payout is marked failed for staff to retry."""
    with db_transaction.atomic():
        payout = Payout.objects.select_for_update().get(pk=payout_id)
        if payout.status != Payout.Status.PENDING or payout.conversation_id:
            return payout
        try:
            payout.conversation_id = mpesa.b2c_payment(
                originator_id=str(payout.reference), phone=payout.phone_number, amount=payout.amount,
                remarks=f"SafeDeal {payout.get_kind_display()} {payout.transaction.reference}",
                occasion=payout.transaction.reference,
                result_url=callback_url("b2c/result"), timeout_url=callback_url("b2c/timeout"),
            ) or "sent"
            payout.save(update_fields=["conversation_id"])
        except mpesa.MpesaError as error:
            payout.status = Payout.Status.FAILED
            payout.result_desc = str(error)[:255]
            payout.completed_at = timezone.now()
            payout.save()
            logger.error("Payout %s could not be sent: %s", payout.reference, error)
    return payout


@db_transaction.atomic
def finish_payout(payout, *, success, receipt="", result_code=None, result_desc="", staff_user=None):
    """Record the result of a payout. Only the first result counts."""
    payout = Payout.objects.select_for_update().get(pk=payout.pk)
    if payout.status != Payout.Status.PENDING:
        return payout
    payout.status = Payout.Status.SUCCESS if success else Payout.Status.FAILED
    payout.mpesa_receipt = receipt or ""
    payout.result_code = result_code
    payout.result_desc = (result_desc or "")[:255]
    payout.handled_by = staff_user
    payout.completed_at = timezone.now()
    payout.save()

    deal = deals.lock_deal(payout.transaction)
    if not success:
        logger.error("Payout %s failed: %s", payout.reference, result_desc)
        notify(payout.recipient, NotifyKind.DEAL, f"Your payout is delayed: {deal.title}",
               "M-Pesa could not complete the transfer. SafeDeal staff have been alerted and will retry.",
               _link(deal))
        return payout

    via = f" M-Pesa receipt {payout.mpesa_receipt}." if payout.mpesa_receipt else ""
    note = f"KES {payout.amount:,.0f} sent to the {'seller' if payout.kind == Payout.Kind.RELEASE else 'buyer'}.{via}"
    if payout.kind == Payout.Kind.REFUND and deal.status == TransactionStatus.REFUND_PENDING:
        deals.mark_refunded(deal, note)
    else:
        deals.record_payout(deal, note)
        notify(payout.recipient, NotifyKind.DEAL, f"Money sent: {deal.title}", note, _link(deal))
    return payout


def retry_payout(payout, staff_user):
    """Staff: send a failed payout again, as a new payout."""
    if payout.status != Payout.Status.FAILED:
        raise PaymentError("Only a failed payout can be sent again.")
    with db_transaction.atomic():
        deal = deals.lock_deal(payout.transaction)
        new = create_payout(deal, kind=payout.kind, amount=payout.amount, recipient=payout.recipient,
                            phone=payout.recipient.phone_number or payout.phone_number)
        new.handled_by = staff_user
        new.save(update_fields=["handled_by"])
    return new
