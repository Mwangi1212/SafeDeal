"""M-Pesa operations: the buyer paying into escrow, and withdrawals from a
wallet to the user's own M-Pesa number. The amounts are booked in the
wallet ledger (apps/wallet/services.py), which is where balances come from.

Paying in (buyer -> SafeDeal):
  1. start_payment() sends an STK Push: the buyer's phone shows an M-Pesa
     PIN prompt for the deal's total.
  2. The result arrives one of two ways, whichever is first:
     - Safaricom calls our callback URL (views.StkCallbackView), or
     - the deal page keeps asking (refresh_payment), and after a few
       seconds we ask Safaricom ourselves (STK Push Query).
  3. finish_payment() records the result in the ledger. On success the
     money is protected on the deal, the deal moves to "payment secured"
     and the seller's dispatch clock starts. A failure is recorded too.

Deposits (user's M-Pesa -> their wallet): start_deposit() sends an STK
Push for an amount the user chooses; on success the money goes to their
available balance. It can then pay for a deal (pay_from_wallet) or be
withdrawn.

Withdrawals (wallet -> user's M-Pesa), started by wallet.withdraw():
  send_payout() makes the B2C request only after the database change is
  saved (on_commit), so a rolled-back withdrawal can never send money.
  Safaricom reports the result to views.B2cResultView -> finish_payout().

Modes, chosen from settings (see payment_mode / payout_mode):
  mpesa      Daraja credentials are set: real API calls (sandbox or live).
  simulated  no credentials: test mode, nothing reaches Safaricom.
  manual     (withdrawals only) STK Push is set up but B2C is not: they wait
             for staff to send them and record the M-Pesa receipt in admin.
"""
import logging
import secrets
from decimal import Decimal

from django.conf import settings
from django.core.cache import cache
from django.core.exceptions import ValidationError
from django.db import transaction as db_transaction
from django.utils import timezone

from apps.accounts.models import User
from apps.accounts.phone import normalize_phone
from apps.transactions import services as deals
from apps.transactions.models import Side, TransactionStatus

from apps.wallet import services as wallet

from . import mpesa
from .models import Payment, Payout, Provider

logger = logging.getLogger(__name__)

# Ask Safaricom for the result once a prompt is this old (seconds)...
QUERY_AFTER_SECONDS = 10
# ...at most this often per payment (Daraja limits how fast we may ask)...
QUERY_EVERY_SECONDS = 8
# ...and give up on it after this long: STK prompts expire on the phone
# after about a minute. A payment the buyer did complete still counts if
# Safaricom's callback arrives later (see finish_payment).
ABANDON_AFTER_SECONDS = 150
# Deposit limits, whole shillings. M-Pesa itself caps one payment.
MIN_DEPOSIT = Decimal("10")
MAX_DEPOSIT = Decimal("150000")


class PaymentError(Exception):
    """A rule was broken or M-Pesa refused. The message is safe to show."""


def payment_mode():
    return Provider.MPESA if mpesa.stk_configured() else Provider.SIMULATED


def payout_mode():
    if mpesa.b2c_configured():
        return Provider.MPESA
    return Provider.MANUAL if mpesa.stk_configured() else Provider.SIMULATED


def callback_url(path):
    """Where Safaricom sends results. The path avoids words such as "mpesa"
    and "safaricom", which Daraja refuses in callback URLs.

    Daraja also refuses anything but an https:// address. On a laptop
    (http://localhost) Safaricom couldn't reach us anyway, so we give it an
    address that can never resolve (".invalid" is reserved for this) and
    learn the result by asking Safaricom instead (refresh_payment)."""
    base = settings.MPESA_CALLBACK_BASE_URL
    if not base.startswith("https://"):
        base = "https://callbacks-unreachable.invalid"
    return f"{base}/api/payments/callbacks/{settings.MPESA_CALLBACK_SECRET}/{path}/"


def _simulated_receipt():
    return "SIM" + secrets.token_hex(4).upper()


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


def _mpesa_phone(phone_number):
    try:
        phone = normalize_phone(phone_number)
        mpesa.msisdn(phone)  # must be a Kenyan mobile number
    except ValidationError as error:
        raise PaymentError(error.messages[0]) from None
    except mpesa.MpesaError as error:
        raise PaymentError(str(error)) from None
    return phone


def _send_prompt(payment, account_reference, description):
    """Ask Safaricom to show the PIN prompt for a new payment. On refusal
    the payment is saved as failed and the reason returned (the caller
    raises it after the database change is saved)."""
    if payment.provider != Provider.MPESA:
        return None
    refused = None
    try:
        ids = mpesa.stk_push(
            phone=payment.phone_number, amount=payment.amount, account_reference=account_reference,
            description=description, callback_url=callback_url("stk"),
        )
    except mpesa.MpesaError as error:
        refused = str(error)
        payment.status = Payment.Status.FAILED
        payment.result_desc = refused[:255]
        payment.completed_at = timezone.now()
    else:
        payment.merchant_request_id = ids["merchant_request_id"]
        payment.checkout_request_id = ids["checkout_request_id"]
    payment.save()
    return refused


def start_payment(user, deal, phone_number):
    """Send the M-Pesa PIN prompt for the deal's total to `phone_number`.
    Returns the Payment (status pending)."""
    phone = _mpesa_phone(phone_number)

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
        # Keep a refused attempt on record: raise only after saving it.
        refused = _send_prompt(payment, deal.reference, "SafeDeal")
        logger.info("Payment %s started for deal %s (%s).", payment.reference, deal.reference, payment.provider)
    if refused:
        raise PaymentError(refused)
    return payment


def pay_from_wallet(user, deal):
    """Pay the deal's total from the buyer's available wallet balance. No
    M-Pesa prompt: the money moves inside the ledger at once and is
    protected on the deal exactly like an M-Pesa payment. Returns the deal."""
    deal = deals.process_if_overdue(deal)
    with db_transaction.atomic():
        # Lock the buyer's row: a withdrawal at the same moment can't spend the same money.
        user = User.objects.select_for_update().get(pk=user.pk)
        deal = deals.lock_deal(deal)
        problem = check_can_pay(user, deal)
        if problem:
            raise PaymentError(problem)
        if pending_payment(deal):
            raise PaymentError("An M-Pesa payment for this deal is in progress. Finish or cancel it first.")
        total = deal.fees()["buyer_pays"]
        available = wallet.balance(user, wallet.Account.AVAILABLE)
        if available < total:
            raise PaymentError(f"Your wallet has {wallet._money(available)}. This deal needs {wallet._money(total)}.")
        payment = Payment.objects.create(
            transaction=deal, payer=user, phone_number="", amount=total, provider=Provider.WALLET,
            status=Payment.Status.SUCCESS, result_code=0, result_desc="Paid from the SafeDeal wallet.",
            completed_at=timezone.now(),
        )
        wallet.record_wallet_payment(payment, deal)
        deals.payment_secured(deal, payment)
    return deal


# --- Deposits -------------------------------------------------------------------

def pending_deposit(user):
    cutoff = timezone.now() - deals.PAYMENT_GRACE
    return Payment.objects.filter(
        payer=user, purpose=Payment.Purpose.DEPOSIT, status=Payment.Status.PENDING, created_at__gte=cutoff,
    ).first()


def start_deposit(user, phone_number, amount):
    """Send an M-Pesa PIN prompt to add `amount` to the user's wallet."""
    try:
        amount = Decimal(str(amount))
    except Exception:
        raise PaymentError("Enter the amount as a number, for example 1500.") from None
    if amount != amount.to_integral_value() or amount <= 0:
        raise PaymentError("Enter a whole number of shillings.")
    if amount < MIN_DEPOSIT:
        raise PaymentError(f"The smallest deposit is KES {MIN_DEPOSIT:,.0f}.")
    if amount > MAX_DEPOSIT:
        raise PaymentError(f"The largest deposit is KES {MAX_DEPOSIT:,.0f}.")
    phone = _mpesa_phone(phone_number)
    with db_transaction.atomic():
        user = User.objects.select_for_update().get(pk=user.pk)
        busy = pending_deposit(user)
        if busy:
            return busy  # one prompt at a time
        payment = Payment.objects.create(
            purpose=Payment.Purpose.DEPOSIT, transaction=None, payer=user, phone_number=phone,
            amount=amount, provider=payment_mode(),
        )
        refused = _send_prompt(payment, "SafeDeal", "Wallet deposit")
        logger.info("Deposit %s started (%s).", payment.reference, payment.provider)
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
    if not cache.add(f"stk-query-{payment.pk}", 1, QUERY_EVERY_SECONDS) and age <= ABANDON_AFTER_SECONDS:
        return payment  # asked Safaricom a moment ago
    try:
        result = mpesa.stk_query(payment.checkout_request_id)
    except mpesa.MpesaError:
        result = None  # couldn't ask: same as "no answer yet"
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
        return finish_payment(payment, result_code=mpesa.RESULT_SUCCESS, result_desc="Payment approved.",
                              receipt=_simulated_receipt())
    return finish_payment(payment, result_code=mpesa.RESULT_CANCELLED_BY_USER,
                          result_desc="Payment declined.")


@db_transaction.atomic
def finish_payment(payment, *, result_code, result_desc="", receipt="", amount=None):
    """Record M-Pesa's answer. Safe to call more than once for the same
    payment (callback and query can both arrive): only the first counts."""
    payment = Payment.objects.select_for_update().get(pk=payment.pk)
    if not payment.is_pending:
        late_success = (result_code == mpesa.RESULT_SUCCESS and receipt and payment.provider == Provider.MPESA
                        and payment.status in (Payment.Status.FAILED, Payment.Status.CANCELLED))
        if not late_success:
            if receipt and not payment.mpesa_receipt:  # the callback brings the receipt the query lacked
                payment.mpesa_receipt = receipt
                payment.save(update_fields=["mpesa_receipt"])
            return payment
        # We gave up on this payment (the prompt seemed to expire) but the
        # buyer did pay: Safaricom's receipt proves it. The money must count.
        logger.warning("Payment %s marked %s earlier, but M-Pesa reports it paid (%s). Recording it.",
                       payment.reference, payment.status, receipt)

    payment.result_code = result_code
    if result_code != mpesa.RESULT_SUCCESS and payment.provider == Provider.MPESA:
        logger.info("Payment %s: M-Pesa result %s (%s).", payment.reference, result_code, result_desc)
        result_desc = mpesa.result_message(result_code, result_desc)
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
        wallet.record_payment_failed(payment, payment.transaction)
        return payment

    payment.status = Payment.Status.SUCCESS
    payment.save()
    if payment.purpose == Payment.Purpose.DEPOSIT:
        wallet.record_deposit(payment)
        return payment
    deal = deals.lock_deal(payment.transaction)
    if deal.status == TransactionStatus.AWAITING_PAYMENT:
        wallet.record_payment(payment, deal)
        deals.payment_secured(deal, payment)
    else:
        # The money arrived after the deal was closed (or a second payment
        # went through). It isn't SafeDeal's to keep: it goes to the buyer's
        # available balance, from where they can withdraw it.
        logger.warning("Payment %s arrived for deal %s in status %s; crediting the buyer's wallet.",
                       payment.reference, deal.reference, deal.status)
        wallet.record_late_payment(payment, deal)
    return payment


# --- Withdrawals ----------------------------------------------------------------

def send_payout(payout_id):
    """Send a queued withdrawal through M-Pesa B2C. Runs after the database
    change is saved. If M-Pesa refuses, the withdrawal fails and the money
    goes back to the user's available balance."""
    with db_transaction.atomic():
        payout = Payout.objects.select_for_update().get(pk=payout_id)
        if payout.status != Payout.Status.PENDING or payout.conversation_id:
            return payout
        try:
            payout.conversation_id = mpesa.b2c_payment(
                originator_id=str(payout.reference), phone=payout.phone_number, amount=payout.amount,
                remarks="SafeDeal wallet withdrawal", occasion="Withdrawal",
                result_url=callback_url("b2c/result"), timeout_url=callback_url("b2c/timeout"),
            ) or "sent"
            payout.save(update_fields=["conversation_id"])
        except mpesa.MpesaError as error:
            logger.error("Withdrawal %s could not be sent: %s", payout.reference, error)
            return finish_payout(payout, success=False, result_desc=str(error))
    return payout


# --- Reversals (staff only) ------------------------------------------------------

def reversal_mode(payment=None):
    # A test-mode payment (receipt "SIM...") never reached Safaricom, so it is
    # reversed in test mode too; sending its made-up receipt to M-Pesa would fail.
    if payment is not None and payment.provider == Provider.SIMULATED:
        return Provider.SIMULATED
    if mpesa.reversal_configured():
        return Provider.MPESA
    return Provider.MANUAL if mpesa.stk_configured() else Provider.SIMULATED


def check_can_reverse(payment):
    """Why this payment can't be reversed now, or None if it can.

    Only money sitting in the payer's available balance can go back: a
    deposit they haven't spent, a refunded deal or a late payment. Money
    protected in a live deal stays there until the deal ends, so a reversal
    can never pull it out from under a seller."""
    if payment.status != Payment.Status.SUCCESS:
        return "Only a successful payment can be reversed."
    if payment.provider not in (Provider.MPESA, Provider.SIMULATED) or not payment.mpesa_receipt:
        if payment.provider == Provider.WALLET:
            return ("This was paid from the SafeDeal wallet, not M-Pesa, so there is nothing to reverse. "
                    "Refund the deal; the money goes back to the buyer's wallet and they can withdraw it.")
        return "Only an M-Pesa payment with a receipt number can be reversed."
    if payment.reversals.exclude(status=Payout.Status.FAILED).exists():
        return "This payment has already been reversed (or a reversal is in progress)."
    available = wallet.balance(payment.payer, wallet.Account.AVAILABLE)
    if available < payment.amount:
        return (f"The payer's available balance is {wallet._money(available)}, less than the "
                f"{wallet._money(payment.amount)} paid. Money protected in a deal can't be reversed. "
                "Refund the deal first (Disputes → decide → refund), then reverse.")
    return None


def reverse_payment(payment, *, staff_user, reason=""):
    """Send an M-Pesa payment back to the number it came from, in full."""
    with db_transaction.atomic():
        User.objects.select_for_update().get(pk=payment.payer_id)  # one money move per payer at a time
        payment = Payment.objects.select_for_update().get(pk=payment.pk)
        problem = check_can_reverse(payment)
        if problem:
            raise PaymentError(problem)
        payout = Payout.objects.create(
            kind=Payout.Kind.REVERSAL, reverses=payment, transaction=payment.transaction,
            recipient=payment.payer, phone_number=payment.phone_number, amount=payment.amount,
            provider=reversal_mode(payment), reason=(reason or "").strip()[:200], handled_by=staff_user,
        )
        wallet.start_reversal(payout)
        logger.info("Reversal %s of payment %s (KES %s) requested by %s.",
                    payout.reference, payment.reference, payment.amount, staff_user)
        if payout.provider == Provider.SIMULATED:
            finish_payout(payout, success=True, receipt="SIM" + secrets.token_hex(4).upper(),
                          result_desc="Reversed.", staff_user=staff_user)
        elif payout.provider == Provider.MPESA:
            db_transaction.on_commit(lambda: send_reversal(payout.pk))
        else:
            logger.warning("Reversal %s is waiting for staff to do it on the M-Pesa portal.", payout.reference)
    payout.refresh_from_db()
    return payout


def send_reversal(payout_id):
    """Ask Safaricom to reverse. If it refuses, the reversal fails and the
    money goes back to the payer's available balance."""
    with db_transaction.atomic():
        payout = Payout.objects.select_for_update(of=("self",)).select_related("reverses").get(pk=payout_id)
        if payout.status != Payout.Status.PENDING or payout.conversation_id:
            return payout
        try:
            payout.conversation_id = mpesa.reversal(
                receipt=payout.reverses.mpesa_receipt, amount=payout.amount,
                remarks=payout.reason or "SafeDeal reversal",
                result_url=callback_url("reversal/result"), timeout_url=callback_url("reversal/timeout"),
            ) or "sent"
            payout.save(update_fields=["conversation_id"])
        except mpesa.MpesaError as error:
            logger.error("Reversal %s could not be sent: %s", payout.reference, error)
            return finish_payout(payout, success=False, result_desc=str(error))
    return payout


@db_transaction.atomic
def finish_payout(payout, *, success, receipt="", result_code=None, result_desc="", staff_user=None):
    """Record the result of a withdrawal (from M-Pesa, or staff for a manual
    one). Only the first result counts."""
    payout = Payout.objects.select_for_update().get(pk=payout.pk)
    if payout.status != Payout.Status.PENDING:
        return payout
    payout.status = Payout.Status.SUCCESS if success else Payout.Status.FAILED
    payout.mpesa_receipt = receipt or ""
    payout.result_code = result_code
    payout.result_desc = (result_desc or "")[:255]
    payout.handled_by = staff_user or payout.handled_by
    payout.completed_at = timezone.now()
    payout.save()
    if payout.kind == Payout.Kind.WITHDRAWAL:
        wallet.finish_withdrawal(payout, success)
    elif payout.kind == Payout.Kind.REVERSAL:
        wallet.finish_reversal(payout, success)
    else:
        logger.warning("Payout %s (%s) finished outside the wallet flow.", payout.reference, payout.kind)
    return payout
